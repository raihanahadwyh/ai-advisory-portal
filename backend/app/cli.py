"""Command-line tasks.

python -m app.cli index   Inspect and index every PDF in data/documents. Safe to run again: it continues.
python -m app.cli catalogue   Check data/catalogue.csv and show the report. Add --import to put it in use.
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
from app.csv_import.pipeline import to_csv
from app.database.models import Document, DocumentChunk, DocumentStatus, User
from app.database.session import new_session
from app.services.catalogue import active_import, check, in_use, load_at_start, put_in_use
from app.services.documents import (
    chunk_progress,
    mark_outdated,
    process_document,
    readable_documents,
    restart,
    store_upload,
)
from app.services.questions import run_workflow, to_answer
from app.services.recommendations import all_products, to_result
from app.services.recommendations import run_workflow as run_recommendation
from app.services.users import seed_accounts

EVALS = Path(__file__).parents[1] / "evals"


def index(folder: Path, all_open: bool = False) -> int:
    files = sorted(folder.glob("*.pdf"))
    with new_session() as db:
        seed_accounts(db, get_settings())
        admin = db.scalars(select(User).where(User.email == get_settings().admin_email.strip().lower())).one()
        for path in files:
            try:
                with path.open("rb") as stream:
                    document = store_upload(db, stream, path.name, None, admin, only_official=not all_open)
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


MOST_SKIPPED = 5  # then the AI service is really down


def expected_pages(case: dict, data: dict, ids: dict[str, int]) -> set[tuple[int, int]]:
    """(document, page) that may be cited. Another copy may lack a blank page, so later pages move forward."""
    expected = set()
    for name, pages in case.get("pages", {}).items():
        for sha in set(data["documents"][name]) & set(ids):
            removed = data["removed_pages"].get(sha, [])
            expected |= {(ids[sha], p - sum(r < p for r in removed)) for p in pages if p not in removed}
    return expected


def evaluate(pause: float, only: str | None, show: bool) -> int:
    data = json.loads((EVALS / "questions.json").read_text(encoding="utf-8"))
    cases = [c for c in data["cases"] if only is None or only in c["id"]]
    totals: dict[str, list[bool]] = {}
    failures, skipped = [], []
    settings = get_settings()
    print(f"{settings.llm_model}, {settings.embedding_model}, question set {data['version']}\n")

    with new_session() as db:
        documents = readable_documents(db)
        ids = {d.sha256: d.id for d in documents}
        if missing := [name for name, copies in data["documents"].items() if not set(copies) & set(ids)]:
            print(f"This test needs its own documents. No known copy is searchable for: {', '.join(missing)}")
            print("The portal itself works with any PDF. See the page Dokumen for what it has now.")
            return 1
        for case in cases:
            expected = expected_pages(case, data, ids)
            trace, started = Trace(), time.perf_counter()
            try:
                state = run_workflow(db, get_llm(), get_embedder(), case["question"], trace, documents)
            except AiError as exc:
                skipped.append(case["id"])
                print(f"skip {case['id']:22} {exc}")
                if exc.code != "ai_unavailable" or len(skipped) == MOST_SKIPPED:
                    print("STOPPED. Try again later.")
                    break
                continue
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
                names = {d.id: d.name[:40] for d in documents}
                pages = sorted((c.document[:40], c.pdf_page) for c in answer.citations)
                searched = sorted((names[d], page) for d, page in found)
                text = answer.message or " ".join(s.text for s in answer.statements)
                failures.append(
                    f"{case['id']}: {', '.join(wrong)}\n  Q: {case['question']}\n  A: {text}\n"
                    f"  Found: {searched}\n  Cited: {pages}\n  Rejected: {trace.problems}"
                )
            time.sleep(pause)

    _report(totals, failures, skipped)
    return 0


def evaluate_recommendations(pause: float, only: str | None, show: bool) -> int:
    data = json.loads((EVALS / "recommendations.json").read_text(encoding="utf-8"))
    totals: dict[str, list[bool]] = {}
    failures, skipped = [], []
    print(f"{get_settings().llm_model}, scenario set {data['version']}\n")
    with new_session() as db:
        load_at_start(db)
        expected = {case["first"] for case in data["cases"] if "first" in case}
        if missing := sorted(expected - {p.id for p in all_products(db)}):
            print(f"Another catalogue is in use, so results would be meaningless. Missing: {', '.join(missing)}")
            return 1
        for case in data["cases"]:
            if only and only not in case["id"]:
                continue
            trace = Trace()
            try:
                state = run_recommendation(db, get_llm(), case["need"], False, trace)
            except AiError as exc:
                skipped.append(case["id"])
                print(f"skip {case['id']:22} {exc}")
                if exc.code != "ai_unavailable" or len(skipped) == MOST_SKIPPED:
                    print("STOPPED. Try again later.")
                    break
                continue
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
    _report(totals, failures, skipped)
    return 0


def _report(totals: dict[str, list[bool]], failures: list[str], skipped: list[str]) -> None:
    print("\nSummary")
    for name, results in totals.items():
        print(f"  {name:28} {sum(results)}/{len(results)}")
    if skipped:
        print(f"\nNot counted, because the AI service did not answer: {', '.join(skipped)}")
        print("Run each one again with: --only <name>")
    if failures:
        print("\nFailures\n" + "\n".join(failures))
    print("\nAlso read the answers yourself (add --show). These checks do not prove that each sentence is right.")


def catalogue(file: str | None, use: bool, accept: bool, show_cleaned: bool) -> int:
    """Check a catalogue. It is put in use only when asked, and never with an error in it."""
    path = get_settings().catalogue_file
    if file:
        # Only a file inside the data folder: a name, not a path.
        if Path(file).name != file or "\\" in file:
            print("Give the name of a file in the data folder, without a path.")
            return 1
        path = path.parent / file
    if not path.is_file():
        print(f"{path.name} was not found in the data folder.")
        return 1
    with new_session() as db:
        candidate = check(db, path.name, path.read_bytes())
        print(candidate.report.text())
        print(f"Products      {len(candidate.products)} can be recommended")
        if show_cleaned:
            print("\nCleaned copy\n" + to_csv(candidate.cleaned.records))
        active = active_import(db)
        print(f"In use now    {active.filename}, SHA-256 {active.sha256[:12]}..." if active else "In use now    none")
        if not candidate.usable:
            print("\nNothing was changed. Correct the errors, or upload the file in the portal to review new purposes.")
            return 1
        if in_use(db, candidate):
            print("\nThis file is already in use.")
            return 0
        if not use:
            print("\nNothing was changed. To use this file, add --import.")
            return 0
        if candidate.report.needs_a_person and not accept:
            print("\nNothing was changed. Read the warnings. To accept them, add --import --accept-warnings.")
            return 1
        put_in_use(db, candidate)
    print("\nThe new catalogue is in use. No restart is needed.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    task = commands.add_parser("index", help="index the PDFs in data/documents")
    task.add_argument(
        "--all-open", action="store_true", help="you confirm that every PDF in the folder is Terbuka (open)"
    )
    table = commands.add_parser("catalogue", help="check data/catalogue.csv, and put it in use with --import")
    table.add_argument("--file", help="another file in the data folder")
    table.add_argument("--import", dest="use", action="store_true", help="put the checked catalogue in use")
    table.add_argument("--accept-warnings", action="store_true", help="you have read the warnings")
    table.add_argument("--cleaned", action="store_true", help="print the cleaned copy")
    for name, subject in (("eval", "document questions"), ("eval-recommend", "product recommendations")):
        evaluation = commands.add_parser(name, help=f"evaluate {subject}")
        evaluation.add_argument("--pause", type=float, default=12, help="seconds between cases, for free-tier limits")
        evaluation.add_argument("--only", help="run cases whose ID contains this text")
        evaluation.add_argument("--show", action="store_true", help="print every answer")
    arguments = parser.parse_args()
    if arguments.command == "index":
        return index(REPO_ROOT / "data" / "documents", arguments.all_open)
    if arguments.command == "catalogue":
        return catalogue(arguments.file, arguments.use, arguments.accept_warnings, arguments.cleaned)
    run = evaluate if arguments.command == "eval" else evaluate_recommendations
    return run(arguments.pause, arguments.only, arguments.show)


if __name__ == "__main__":
    sys.exit(main())
