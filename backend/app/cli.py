"""Command-line tasks.

python -m app.cli index   Inspect and index every PDF in data/documents. Safe to run again: it continues.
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
from app.ai.ingestion.scanner import ScanIncomplete, get_scanner
from app.ai.recommender.ranking import MatchClass
from app.ai.workflow import Trace
from app.core.config import REPO_ROOT, get_settings
from app.core.errors import AppError
from app.database.models import Document, DocumentChunk, DocumentStatus, User
from app.database.session import new_session
from app.services.documents import (
    chunk_progress,
    mark_outdated,
    process_document,
    readable_documents,
    restart,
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
                    document = store_upload(db, stream, path.name, None, admin, only_official=True)
                print(f"Added to quarantine: {document.name}")
            except AppError as exc:
                print(f"{path.name}: {exc.message}")
        mark_outdated(db)
        documents = db.scalars(select(Document).order_by(Document.id)).all()
        for document in documents:
            if document.status == DocumentStatus.FAILED or (
                document.status == DocumentStatus.QUARANTINED and document.stage is None and document.error_code
            ):
                restart(db, document.id, admin, "continue")
    if not documents:
        print(f"No PDFs found in {folder}, and none uploaded.")
        return 1
    if any(d.status == DocumentStatus.QUARANTINED for d in documents) and not _wait_for_scanner():
        return 1

    unfinished = 0
    for document in documents:
        # The running portal may take the same document first. Only one of them gets it.
        job = threading.Thread(target=process_document, args=(document.id,))
        job.start()
        shown = None
        while True:
            job.join(3)
            with new_session() as db:
                result = db.get_one(Document, document.id)
                done, total = chunk_progress(db).get(document.id, (0, 0))
            step = (result.stage, done, total)
            if step != shown and result.stage:
                progress = f", {done} of {total} passages" if result.stage == "embedding" else ""
                print(f"  {document.name}: {result.stage.replace('_', ' ')}{progress}", flush=True)
                shown = step
            if not job.is_alive() and result.stage is None:
                break
        reason = f" ({result.error or result.error_code})" if result.error_code else ""
        print(f"{result.status.upper()}: {result.name}{reason}")
        unfinished += result.status not in (DocumentStatus.SEARCHABLE, DocumentStatus.REJECTED)
    return 1 if unfinished else 0


def _wait_for_scanner(minutes: int = 15) -> bool:
    """On its first start the scanner downloads its signatures, which takes a few minutes."""
    for attempt in range(minutes * 6):
        try:
            print(f"Malware scanner: {get_scanner().version()}")
            return True
        except ScanIncomplete as exc:
            if attempt == 0:
                print(
                    f"Waiting for the malware scanner ({exc}). Documents stay in quarantine until it answers.",
                    flush=True,
                )
            time.sleep(10)
    print("The malware scanner did not answer. See 'Malware scanner' in the README.")
    return False


def evaluate(pause: float, only: str | None, show: bool) -> int:
    data = json.loads((EVALS / "questions.json").read_text(encoding="utf-8"))
    cases = [c for c in data["cases"] if only is None or only in c["id"]]
    totals: dict[str, list[bool]] = {}
    failures = []
    settings = get_settings()
    print(f"{settings.llm_model}, {settings.embedding_model}, question set {data['version']}\n")

    with new_session() as db:
        documents = readable_documents(db)
        ids = {d.sha256: d.id for d in documents}
        if missing := [name for name, sha in data["documents"].items() if sha not in ids]:
            print(f"Not indexed, so results would be meaningless: {', '.join(missing)}")
            return 1
        for case in cases:
            expected = {(ids[data["documents"][d]], p) for d, pages in case.get("pages", {}).items() for p in pages}
            trace, started = Trace(), time.perf_counter()
            try:
                state = run_workflow(db, get_llm(), get_embedder(), case["question"], trace, documents)
            except AiError as exc:
                print(f"STOPPED at {case['id']}: {exc}")
                return 1
            answer = to_answer(state, documents)
            chunks = [item["chunk"] for item in trace.evidence]
            pages_found = select(DocumentChunk.document_id, DocumentChunk.pdf_page).where(DocumentChunk.id.in_(chunks))
            found = {tuple(row) for row in db.execute(pages_found)}
            used = [state["evidence"][c.passage - 1] for s in state.get("statements", []) for c in s.citations]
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
                print(f"       {answer.intro or answer.message or ''} (double-checked: {answer.verified})")
                for statement in answer.statements:
                    print(f"       {statement.text} {statement.citations}")
                for citation in answer.citations:
                    print(f"       [{citation.number}] {citation.document}, PDF page {citation.pdf_page}")
                for part in answer.not_covered:
                    print(f"       Not found: {part}")
                for other in answer.separate:
                    print(f"       Another document has its own answer: {other.name}")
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
            result = to_result(state, case["need"])
            shown = result.products
            ids = [p.id for p in shown]
            checks = {
                f"outcome: {case['status']}": result.status == case["status"],
                "language": result.language == case["language"],
            }
            if "first" in case:
                checks["first product"] = ids[:1] == [case["first"]]
                checks["best match"] = shown[0].match == MatchClass.BEST
                if "meets_all" in case:
                    checks["meets everything"] = (result.outcome == "matched") == case["meets_all"]
                checks["reasons passed checks"] = not trace.problems
            if case["includes"]:
                checks["also includes"] = set(case["includes"]) <= set(ids)
            if case["status"] in ("recommended", "no_match"):
                checks["three products"] = len(ids) == 3
            if "count" in case:
                checks["first count"] = shown[0].count == case["count"]
            for name, passed in checks.items():
                totals.setdefault(name, []).append(passed)
            wrong = [name for name, passed in checks.items() if not passed]
            labels = " ".join(p.id + {"best": "", "alternative": "*", "related": "~"}[p.match] for p in shown)
            print(f"{'FAIL' if wrong else 'ok  '} {case['id']:22} {result.status:12} {labels}")
            if show:
                for line in ([result.message] if result.message else []) + [
                    f"{p.id}: {p.count}. {p.reason} Main gap: {p.gap}" for p in shown
                ]:
                    print(f"       {line}")
            if wrong:
                understood = [f"{q.label} ({q.state})" for q in result.requirements]
                failures.append(
                    f"{case['id']}: {', '.join(wrong)}\n  Need: {case['need']}\n  Understood: {understood}\n"
                    f"  Shown: {ids} {result.message or ''}\n  Problems: {trace.problems}"
                )
            time.sleep(pause)
    print("\n* alternative, ~ related option")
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
        evaluation.add_argument("--pause", type=float, default=12, help="seconds between cases, for free-tier limits")
        evaluation.add_argument("--only", help="run cases whose ID contains this text")
        evaluation.add_argument("--show", action="store_true", help="print every answer")
    arguments = parser.parse_args()
    if arguments.command == "index":
        return index(REPO_ROOT / "data" / "documents")
    run = evaluate if arguments.command == "eval" else evaluate_recommendations
    return run(arguments.pause, arguments.only, arguments.show)


if __name__ == "__main__":
    sys.exit(main())
