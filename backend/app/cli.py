"""Command-line tasks.

python -m app.cli index   Index every PDF in data/documents. Safe to run again: it continues.
python -m app.cli eval    Ask the evaluation questions and report the results.
"""

import argparse
import json
import sys
import threading
import time
from pathlib import Path

from sqlalchemy import select

from app.ai.gemini import AiError, get_embedder, get_llm
from app.ai.workflow import Trace
from app.core.config import REPO_ROOT, get_settings
from app.core.errors import AppError
from app.database.models import Document, DocumentChunk, DocumentStatus, User
from app.database.session import new_session
from app.services.documents import (
    BUSY,
    chunk_progress,
    mark_outdated,
    process_document,
    reset_for_processing,
    store_upload,
)
from app.services.questions import run_workflow, to_answer
from app.services.recommendations import run_workflow as run_recommendation
from app.services.recommendations import sync_catalogue, to_result
from app.services.users import seed_accounts

EVALS = Path(__file__).parents[1] / "evals"


def index(folder: Path) -> int:
    files = sorted(folder.glob("*.pdf"))
    with new_session() as db:
        seed_accounts(db, get_settings())
        admin = db.scalars(select(User).where(User.email == get_settings().admin_email.strip().lower())).one()
        for path in files:
            try:
                with path.open("rb") as stream:
                    document = store_upload(db, stream, path.name, None, admin)
                print(f"Added {document.name}")
            except AppError as exc:
                print(f"{path.name}: {exc.message}")
        mark_outdated(db)
        documents = db.scalars(select(Document).order_by(Document.id)).all()
    if not documents:
        print(f"No PDFs found in {folder}, and none uploaded.")
        return 1

    failed = 0
    for document in documents:
        if document.status == DocumentStatus.INDEXED:
            print(f"Already indexed: {document.name}")
            continue
        if document.status in BUSY and document.status != DocumentStatus.UPLOADED:
            print(f"The portal is already processing: {document.name}")
            continue
        with new_session() as db:
            if document.status != DocumentStatus.UPLOADED:
                reset_for_processing(db, document.id)
        job = threading.Thread(target=process_document, args=(document.id,))
        job.start()
        shown = None
        while job.is_alive():
            job.join(5)
            with new_session() as db:
                done, total = chunk_progress(db).get(document.id, (0, 0))
            if total and (done, total) != shown:
                print(f"  {document.name}: {done} of {total} passages", flush=True)
                shown = (done, total)
        with new_session() as db:
            result = db.get_one(Document, document.id)
            print(f"{result.status.upper()}: {result.name}{'. ' + result.error if result.error else ''}")
            failed += result.status != DocumentStatus.INDEXED
    return 1 if failed else 0


def evaluate(pause: float, only: str | None, show: bool) -> int:
    data = json.loads((EVALS / "questions.json").read_text(encoding="utf-8"))
    cases = [c for c in data["cases"] if only is None or only in c["id"]]
    totals: dict[str, list[bool]] = {}
    failures = []
    settings = get_settings()
    print(f"{settings.llm_model}, {settings.embedding_model}, question set {data['version']}\n")

    with new_session() as db:
        ids = dict(
            db.execute(select(Document.sha256, Document.id).where(Document.status == DocumentStatus.INDEXED)).all()
        )
        if missing := [name for name, sha in data["documents"].items() if sha not in ids]:
            print(f"Not indexed, so results would be meaningless: {', '.join(missing)}")
            return 1
        for case in cases:
            expected = {(ids[data["documents"][d]], p) for d, pages in case.get("pages", {}).items() for p in pages}
            trace, started = Trace(), time.perf_counter()
            try:
                state = run_workflow(db, get_llm(), get_embedder(), case["question"], trace)
            except AiError as exc:
                print(f"STOPPED at {case['id']}: {exc}")
                return 1
            answer = to_answer(state)
            chunks = [item["chunk"] for item in trace.evidence]
            pages_found = select(DocumentChunk.document_id, DocumentChunk.pdf_page).where(DocumentChunk.id.in_(chunks))
            found = {tuple(row) for row in db.execute(pages_found)}
            used = [state["evidence"][n - 1] for s in state.get("statements", []) for n in s.evidence]
            cited = {(e.document_id, e.pdf_page) for e in used}

            checks = {
                f"outcome: {case['expect']}": answer.status == case["expect"],
                "language": answer.language == case["language"],
            }
            if expected:
                checks["expected page retrieved"] = bool(expected & found)
                if answer.status == "answered":
                    checks["expected page cited"] = bool(expected & cited)
            for name, passed in checks.items():
                totals.setdefault(name, []).append(passed)
            wrong = [name for name, passed in checks.items() if not passed]
            seconds = time.perf_counter() - started
            best = max((item["similarity"] for item in trace.evidence), default=0)
            print(f"{'FAIL' if wrong else 'ok  '} {case['id']:22} {answer.status:10} {seconds:5.1f}s  best {best:.2f}")
            if show:
                for statement in answer.statements:
                    print(f"       {statement.text} {statement.citations}")
                for citation in answer.citations:
                    print(f"       [{citation.number}] {citation.document}, PDF page {citation.pdf_page}")
            if wrong:
                pages = sorted((c.document[:40], c.pdf_page) for c in answer.citations)
                text = answer.message or " ".join(s.text for s in answer.statements)
                failures.append(
                    f"{case['id']}: {', '.join(wrong)}\n  Q: {case['question']}\n  A: {text}\n"
                    f"  Cited: {pages}\n  Rejected: {trace.problems}"
                )
            time.sleep(pause)

    _report(totals, failures)
    return 0


def evaluate_recommendations(pause: float, only: str | None, show: bool) -> int:
    data = json.loads((EVALS / "recommendations.json").read_text(encoding="utf-8"))
    totals: dict[str, list[bool]] = {}
    failures = []
    print(f"{get_settings().llm_model}, scenario set {data['version']}\n")
    with new_session() as db:
        sync_catalogue(db)
        for case in data["cases"]:
            if only and only not in case["id"]:
                continue
            trace = Trace()
            try:
                state = run_recommendation(db, get_llm(), case["need"], False, trace)
            except AiError as exc:
                print(f"STOPPED at {case['id']}: {exc}")
                return 1
            result = to_result(state)
            shown = result.exact + result.partial
            ids = [p.id for p in shown]
            checks = {
                f"outcome: {case['status']}": result.status == case["status"],
                "language": result.language == case["language"],
            }
            if "first" in case:
                checks["first product"] = ids[:1] == [case["first"]]
                checks["exact or partial"] = bool(result.exact) == case["first_is_exact"]
                checks["reasons passed checks"] = not trace.problems
            if case["includes"]:
                checks["also includes"] = set(case["includes"]) <= set(ids)
            for name, passed in checks.items():
                totals.setdefault(name, []).append(passed)
            wrong = [name for name, passed in checks.items() if not passed]
            labels = " ".join(f"{p.id}{'' if p in result.exact else '~'}" for p in shown)
            print(f"{'FAIL' if wrong else 'ok  '} {case['id']:22} {result.status:12} {labels}")
            if show:
                for line in ([result.message] if result.message else []) + [f"{p.id}: {p.reason}" for p in shown]:
                    print(f"       {line}")
            if wrong:
                failures.append(
                    f"{case['id']}: {', '.join(wrong)}\n  Need: {case['need']}\n  Understood: {result.understood}\n"
                    f"  Shown: {ids} {result.message or ''}\n  Problems: {trace.problems}"
                )
            time.sleep(pause)
    print("\n~ marks a partial match")
    _report(totals, failures)
    return 0


def _report(totals: dict[str, list[bool]], failures: list[str]) -> None:
    print("\nSummary")
    for name, results in totals.items():
        print(f"  {name:28} {sum(results)}/{len(results)}")
    if failures:
        print("\nFailures\n" + "\n".join(failures))
    print("\nAlso read the answers yourself (add --show). These checks do not prove that each sentence is right.")


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("index", help="index the official PDFs")
    for name, subject in (("eval", "document questions"), ("eval-recommend", "product recommendations")):
        evaluation = commands.add_parser(name, help=f"evaluate {subject}")
        evaluation.add_argument("--pause", type=float, default=8, help="seconds between cases, for free-tier limits")
        evaluation.add_argument("--only", help="run cases whose ID contains this text")
        evaluation.add_argument("--show", action="store_true", help="print every answer")
    arguments = parser.parse_args()
    if arguments.command == "index":
        return index(REPO_ROOT / "data" / "documents")
    run = evaluate if arguments.command == "eval" else evaluate_recommendations
    return run(arguments.pause, arguments.only, arguments.show)


if __name__ == "__main__":
    sys.exit(main())
