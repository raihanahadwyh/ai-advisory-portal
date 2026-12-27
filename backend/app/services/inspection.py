"""Decides whether an uploaded document may enter the AI pipeline.

validate -> malware scan -> active content -> read pages -> look for orders to an AI -> approve
Any check that cannot finish leaves the document in quarantine. Only approve() opens the way to indexing.
"""

import hashlib
import logging
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.ai.ingestion import active_content, injection, sandbox
from app.ai.ingestion.scanner import ScanIncomplete, Scanner, get_scanner
from app.ai.rag.extraction import ExtractedPage, PdfError, assign_printed_pages
from app.core.config import get_settings
from app.database.models import Document, DocumentChunk, DocumentPage, DocumentStatus, ExtractionMethod, User
from app.services import audit

log = logging.getLogger("app.documents")


class Stopped(Exception):
    """The document may not continue. The status says why."""

    def __init__(self, status: DocumentStatus, code: str, **details):
        super().__init__(code)
        self.status, self.code, self.details = status, code, details


def inspect(db: Session, document: Document, scanner: Scanner | None = None) -> bool:
    """Run every check. True only if the document was approved."""
    path = get_settings().storage_dir / document.storage_name
    try:
        report = _validate(db, document, path)
        _scan(db, document, path, scanner, bool(report["active"].get("attachment")))
        _neutralise(db, document, path, report["active"])
        _read(db, document)
        _look_for_orders(db, document, report["suspicious"])
    except Stopped as stop:
        _stop(db, document, stop)
        return False
    except PdfError as exc:  # damaged, encrypted or beyond the limits
        _stop(db, document, Stopped(DocumentStatus.REJECTED, str(exc)))
        return False
    except Exception as exc:
        db.rollback()
        # The type only: a parser's message could repeat text from the document.
        log.error("inspection did not finish", extra={"document_id": document.id, "error_type": type(exc).__name__})
        _stop(db, document, Stopped(DocumentStatus.QUARANTINED, "inspection_incomplete"))
        return False
    approve(db, document, None)
    return True


def approve(db: Session, document: Document, actor: User | None, **details) -> None:
    document.status, document.stage = DocumentStatus.READY, None
    document.error_code, document.error, document.findings = None, None, []
    document.approved_at, document.approved_by = datetime.now(UTC), actor.id if actor else None
    outcome = "by_reviewer" if actor else "all_checks_passed"
    audit.record(db, "approved", outcome, document, actor, **details)
    db.commit()


def _stage(db: Session, document: Document, stage: str) -> None:
    document.stage = stage
    db.commit()


def _validate(db: Session, document: Document, path: Path) -> dict:
    _stage(db, document, "validating")
    settings = get_settings()
    if not path.is_file():
        raise Stopped(DocumentStatus.QUARANTINED, "file_missing")
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != document.sha256:
            raise Stopped(DocumentStatus.REJECTED, "file_changed")
    report = sandbox.inspect(path)
    document.page_count = report["pages"]  # kept even if it is too many, because the message states it
    if report["pages"] > settings.max_pages:
        raise Stopped(DocumentStatus.REJECTED, "page_limit", pages=report["pages"])
    if report["pages"] == 0:
        raise Stopped(DocumentStatus.REJECTED, "damaged")
    audit.record(
        db, "file_validated", "passed", document,
        type="application/pdf", pages=report["pages"], size_bytes=document.size_bytes, parser=active_content.VERSION,
    )  # fmt: skip
    db.commit()
    return report


def _scan(db: Session, document: Document, path: Path, scanner: Scanner | None, attachments: bool) -> None:
    _stage(db, document, "scanning")
    try:
        scanner = scanner or get_scanner()
        result, attached = scanner.scan(path), 0
        if attachments and not result.infected:
            with tempfile.TemporaryDirectory(dir=path.parent) as folder:
                attached = sandbox.unpack_attachments(path, Path(folder))
                for file in sorted(Path(folder).iterdir()):
                    if (result := scanner.scan(file)).infected:
                        break
    except ScanIncomplete as exc:
        raise Stopped(DocumentStatus.QUARANTINED, "scanner_unavailable", cause=str(exc)) from exc
    if result.infected:
        raise Stopped(DocumentStatus.REJECTED, "malware", signature=result.signature, engine=result.engine)
    # Not "clean": the scan only shows that no malware known to these signatures was found.
    audit.record(db, "malware_scan", "none_found", document, engine=result.engine, attachments=attached)
    db.commit()


def _neutralise(db: Session, document: Document, path: Path, active: dict[str, int]) -> None:
    """The original is kept for audit. Everything else uses the copy."""
    _stage(db, document, "active_content")
    if not active:
        audit.record(db, "active_content", "none_found", document)
        db.commit()
        return
    document.status = DocumentStatus.SANITISING
    db.commit()
    name = f"{uuid.uuid4().hex}.pdf"
    target = path.with_name(name)
    try:
        sandbox.sanitise(path, target)  # it also checks that the copy has the same pages and nothing active
        with target.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    if document.sanitised_name:
        path.with_name(document.sanitised_name).unlink(missing_ok=True)
    document.sanitised_name, document.status = name, DocumentStatus.QUARANTINED
    audit.record(
        db, "active_content", "removed", document,
        removed=active, pages=document.page_count, copy_sha256=digest, policy=active_content.VERSION,
    )  # fmt: skip
    db.commit()


def readable_path(document: Document) -> Path:
    """The file that may be read and shown: the copy without active content, if one was needed."""
    return get_settings().storage_dir / (document.sanitised_name or document.storage_name)


def _read(db: Session, document: Document) -> None:
    """Extract the pages not stored yet, in one transaction, so a failure leaves none behind."""
    _stage(db, document, "reading")
    rows = select(DocumentPage).where(DocumentPage.document_id == document.id)
    stored = {page.pdf_page: page for page in db.scalars(rows)}
    missing = [number for number in range(1, document.page_count + 1) if number not in stored]
    if not missing:
        return
    new = list(sandbox.extract(readable_path(document), missing if stored else None))
    if [page.pdf_page for page in new] != missing:
        raise sandbox.InspectionFailed("pages are missing")
    hidden = [page.pdf_page for page in new if page.hidden]
    known = [
        ExtractedPage(p.pdf_page, p.text, ExtractionMethod(p.method), printed_page=p.printed_page)
        for p in stored.values()
    ]
    if not stored:
        assign_printed_pages(new)
    else:  # follow the numbering already inferred from the whole document
        offsets = {p.pdf_page - p.printed_page for p in known if p.printed_page is not None}
        numbered = [p.pdf_page for p in known if p.printed_page is not None]
        for page in new:
            if len(offsets) == 1 and min(numbered) <= page.pdf_page <= max(numbered):
                page.printed_page = page.pdf_page - min(offsets)
    db.add_all(
        DocumentPage(
            document_id=document.id,
            pdf_page=p.pdf_page,
            printed_page=p.printed_page,
            text=p.text,
            method=p.method,
            ocr_confidence=p.ocr_confidence,
        )
        for p in new
    )
    failed = [p for p in new if p.ocr_error]
    document.warning = f"OCR failed on {len(failed)} page(s): {failed[0].ocr_error}." if failed else None
    methods = [str(p.method) for p in new]
    audit.record(
        db, "pages_read", "finished", document,
        methods={m: methods.count(m) for m in sorted(set(methods))}, hidden_text_pages=hidden,
        ocr_languages=get_settings().ocr_languages, ocr_failures=len(failed),
    )  # fmt: skip
    db.commit()


def _look_for_orders(db: Session, document: Document, outside_pages: list[dict]) -> None:
    """Page text, OCR text, metadata, notes, form fields, bookmarks and names are all untrusted."""
    _stage(db, document, "checking_text")
    findings = [{"page": None, "ocr": False, **found} for found in outside_pages]
    for place, text in (("document name", document.name), ("file name", document.original_filename)):
        findings += [{"page": None, "place": place, "ocr": False, "kind": h.kind, "excerpt": h.excerpt}
                     for h in injection.find(text)]  # fmt: skip
    pages = db.scalars(
        select(DocumentPage).where(DocumentPage.document_id == document.id).order_by(DocumentPage.pdf_page)
    ).all()
    for page in pages:
        for hit in injection.find(page.text):
            findings.append(
                {
                    "page": page.pdf_page,
                    "place": "page",
                    "ocr": page.method == ExtractionMethod.OCR,
                    "kind": hit.kind,
                    "excerpt": hit.excerpt,
                }
            )
    if findings:
        document.findings = findings[:200]
        # The record says where and what kind, but not the words.
        where = [{k: v for k, v in f.items() if k != "excerpt"} for f in findings[:50]]
        raise Stopped(
            DocumentStatus.REVIEW, "suspicious_text", found=where, total=len(findings), rules=injection.VERSION
        )
    audit.record(db, "ai_instruction_check", "none_found", document, pages=len(pages), rules=injection.VERSION)
    db.commit()


def _stop(db: Session, document: Document, stop: Stopped) -> None:
    document.status, document.stage = stop.status, None
    document.error_code, document.error = stop.code, None
    document.approved_at = document.approved_by = None
    audit.record(db, "inspection", stop.status, document, reason=stop.code, **stop.details)
    db.commit()
    if stop.status == DocumentStatus.REJECTED:
        for model in (DocumentChunk, DocumentPage):  # an earlier version may have read it already
            db.execute(delete(model).where(model.document_id == document.id))
        db.commit()
        remove_files(document)


def remove_files(document: Document) -> None:
    folder = get_settings().storage_dir
    for name in (document.storage_name, document.sanitised_name):
        if name:
            (folder / name).unlink(missing_ok=True)
