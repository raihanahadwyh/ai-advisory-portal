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
from app.ai.rag.graph import Trace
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
from app.services.users import seed_accounts

EVAL_FILE = Path(__file__).parents[1] / "evals" / "questions.json"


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


def evaluate(pause: float, only: str | None) -> int:
    data = json.loads(EVAL_FILE.read_text(encoding="utf-8"))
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
            if wrong:
                pages = sorted((c.document[:40], c.pdf_page) for c in answer.citations)
                text = answer.message or " ".join(s.text for s in answer.statements)
                failures.append(
                    f"{case['id']}: {', '.join(wrong)}\n  Q: {case['question']}\n  A: {text}\n"
                    f"  Cited: {pages}\n  Rejected: {trace.problems}"
                )
            time.sleep(pause)

    print("\nSummary")
    for name, results in totals.items():
        print(f"  {name:28} {sum(results)}/{len(results)}")
    if failures:
        print("\nFailures\n" + "\n".join(failures))
    print("\nAlso read the answers yourself: these checks do not prove that each statement is supported.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("index", help="index the official PDFs")
    evaluation = commands.add_parser("eval", help="run the evaluation questions")
    evaluation.add_argument("--pause", type=float, default=8, help="seconds between questions, for free-tier limits")
    evaluation.add_argument("--only", help="run cases whose ID contains this text")
    arguments = parser.parse_args()
    if arguments.command == "index":
        return index(REPO_ROOT / "data" / "documents")
    return evaluate(arguments.pause, arguments.only)


if __name__ == "__main__":
    sys.exit(main())
