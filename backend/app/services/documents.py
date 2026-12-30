"""Storing, processing and removing documents."""

import hashlib
import json
import logging
import re
import threading
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai.gemini import AiError, Embedder, get_embedder
from app.ai.ingestion.scanner import ScanIncomplete, Scanner, get_scanner
from app.ai.language import detect_language
from app.ai.rag.chunking import remove_edge_lines, repeated_edge_lines, split_page
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.upload_limit import too_large
from app.database.models import (
    Classification,
    Document,
    DocumentChunk,
    DocumentPage,
    DocumentStatus,
    ExtractionMethod,
    QueryLog,
    User,
)
from app.database.session import new_session
from app.services import audit, inspection

log = logging.getLogger("app.documents")
_BLOCK = 1024 * 1024
BUSY = (DocumentStatus.SANITISING, DocumentStatus.PROCESSING)
RETRY_BY_ITSELF = ("scanner_unavailable", "interrupted")
# Reading a large PDF needs much memory, so documents are handled one after another.
_ONE_AT_A_TIME = threading.Lock()


def store_upload(
    db: Session, stream: BinaryIO, filename: str, name: str | None, user: User,
    issuer: str | None = None, version: str | None = None, only_official: bool = False,
) -> Document:  # fmt: skip
    """Save the file into quarantine. It is not opened here: only its size, name and first bytes are checked.

    The caller has confirmed that it is open (Terbuka). With only_official, nobody was asked, so anything except the
    documents in official_documents.json is refused.
    """
    settings = get_settings()
    filename = Path(filename.replace("\\", "/")).name[:255]
    if not filename.lower().endswith(".pdf"):
        raise AppError(415, "not_a_pdf", "Only PDF files are accepted.")

    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    storage_name = f"{uuid.uuid4().hex}.pdf"  # never built from the user's filename
    path = settings.storage_dir / storage_name
    try:
        size, digest = _write(stream, path, settings.max_upload_mb)
        if duplicate := db.scalar(select(Document).where(Document.sha256 == digest)):
            if duplicate.status == DocumentStatus.REJECTED:
                raise AppError(409, "rejected_before", "This file was rejected earlier. See its entry in the list.")
            raise AppError(409, "duplicate", f'It is already stored as "{duplicate.name}".', title=duplicate.name)
        known = official_details(digest)
        if only_official and not known:
            raise AppError(
                422,
                "not_confirmed_open",
                "nobody confirmed that it is open. Upload it in the portal, or add --all-open.",
            )
        document = Document(
            name=(name or "").strip()[:200] or name_from_filename(filename),
            original_filename=filename,
            storage_name=storage_name,
            sha256=digest,
            size_bytes=size,
            page_count=0,
            status=DocumentStatus.QUARANTINED,
            uploaded_by=user.id,
            classification=Classification.TERBUKA,
            issuer=(issuer or "").strip()[:200] or known.get("issuer"),
            version=(version or "").strip()[:50] or known.get("version"),
            findings=[],
        )
        db.add(document)
        try:
            db.flush()
            audit.record(
                db, "uploaded", "quarantined", document, user, size_bytes=size, classification=document.classification
            )
            db.commit()
        except IntegrityError as exc:  # the same file arrived twice at once
            raise AppError(409, "duplicate", "This file is already stored.", title=filename) from exc
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return document


def official_details(sha256: str) -> dict[str, str]:
    """Details of the documents supplied with the assessment, recognised by their content. Empty for any other."""
    path = get_settings().official_documents_file
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))["documents"].get(sha256, {})


def _write(stream: BinaryIO, path: Path, max_mb: int) -> tuple[int, str]:
    size, digest = stream.seek(0, 2), hashlib.sha256()
    stream.seek(0)
    if size > max_mb * _BLOCK:
        raise too_large(size)
    if size == 0:
        raise AppError(415, "not_a_pdf", "The file is empty.")
    first = True
    with path.open("wb") as target:
        while block := stream.read(_BLOCK):
            if first and not block.startswith(b"%PDF-"):
                raise AppError(415, "not_a_pdf", "The file is not a PDF.")
            first = False
            digest.update(block)
            target.write(block)
    return size, digest.hexdigest()


def name_from_filename(filename: str) -> str:
    return re.sub(r"[_\s]+", " ", Path(filename).stem).strip()[:200] or "Untitled document"


def process_document(document_id: int, scanner: Scanner | None = None, embedder: Embedder | None = None) -> None:
    """Background job: inspect, then index. Finished steps are kept, so a retry continues."""
    with _ONE_AT_A_TIME, new_session() as db:
        if _claim(db, document_id, DocumentStatus.QUARANTINED, DocumentStatus.QUARANTINED, "validating"):
            document = db.get_one(Document, document_id)
            _add_official_details(document)
            if not inspection.inspect(db, document, scanner):
                return
        # Preparing passages sends them to the AI provider, so only open documents get that far.
        if db.get_one(Document, document_id).classification != Classification.TERBUKA:
            return
        if _claim(db, document_id, DocumentStatus.READY, DocumentStatus.PROCESSING, "preparing"):
            _index(db, db.get_one(Document, document_id), embedder)


def _claim(db: Session, document_id: int, old: DocumentStatus, new: DocumentStatus, stage: str) -> bool:
    """One statement, so two jobs cannot take the same document."""
    claimed = db.execute(
        update(Document)
        .where(Document.id == document_id, Document.status == old, Document.stage.is_(None))
        .values(status=new, stage=stage, error=None, error_code=None)
    ).rowcount
    db.commit()
    db.expire_all()
    return bool(claimed)


def name_known_copies(db: Session) -> None:
    """Fills in the issuer and year of a document that is recognised only since the last update."""
    for document in db.scalars(select(Document).where(Document.issuer.is_(None), Document.version.is_(None))):
        if known := official_details(document.sha256):
            document.issuer, document.version = known["issuer"], known["version"]
    db.commit()


def _add_official_details(document: Document) -> None:
    """For documents stored before these fields existed."""
    if document.issuer is None and (known := official_details(document.sha256)):
        document.issuer, document.version = known["issuer"], known["version"]
        document.classification = known["classification"]


def _index(db: Session, document: Document, embedder: Embedder | None) -> None:
    settings, document_id = get_settings(), document.id
    try:
        _drop_outdated_chunks(db, document_id)
        _create_chunks(db, document)
        waiting = select(DocumentChunk.id).where(
            DocumentChunk.document_id == document_id, DocumentChunk.embedding.is_(None)
        )
        if db.scalar(waiting.limit(1)) is not None:
            if embedder is None and settings.gemini_api_key is None:
                document.status, document.stage, document.error_code = DocumentStatus.READY, None, "no_ai_key"
                db.commit()
                return
            document.stage = "embedding"
            db.commit()
            _embed_chunks(db, document_id, embedder or get_embedder(), settings.embedding_batch_size)
        document.status, document.stage = DocumentStatus.SEARCHABLE, None
        audit.record(db, "indexed", "searchable", document, index=settings.index_id)
        db.commit()
    except Exception as exc:
        db.rollback()
        code, message = "processing_failed", None
        if isinstance(exc, AiError):  # expected, and already logged
            code, message = "ai_stopped", str(exc)
        elif isinstance(exc, NoText):
            code = "no_text"
        else:
            log.error("indexing failed", extra={"document_id": document_id, "error_type": type(exc).__name__})
        document.status, document.stage = DocumentStatus.FAILED, None
        document.error_code, document.error = code, message
        audit.record(db, "indexed", "failed", document, reason=code)
        db.commit()


class NoText(Exception):
    """Nothing in the document can be searched."""


def _exists(db: Session, model: type[DocumentPage] | type[DocumentChunk], document_id: int) -> bool:
    return db.scalar(select(model.id).where(model.document_id == document_id).limit(1)) is not None


def _drop_outdated_chunks(db: Session, document_id: int) -> None:
    """Passages made with other settings cannot be mixed with new ones. Page text is kept, so OCR is not repeated."""
    chunks = DocumentChunk.document_id == document_id
    outdated = DocumentChunk.index_id.is_distinct_from(get_settings().index_id)
    if db.scalar(select(DocumentChunk.id).where(chunks, outdated).limit(1)) is not None:
        db.execute(delete(DocumentChunk).where(chunks))
        db.commit()


def _create_chunks(db: Session, document: Document) -> None:
    """Cut passages from pages that have none yet. Pages left out by a reviewer never get any."""
    settings = get_settings()
    pages = db.scalars(
        select(DocumentPage).where(DocumentPage.document_id == document.id).order_by(DocumentPage.pdf_page)
    ).all()
    done = set(db.scalars(select(DocumentChunk.pdf_page).where(DocumentChunk.document_id == document.id)))
    repeated = repeated_edge_lines([page.text for page in pages])
    for page in pages:
        if page.excluded or page.pdf_page in done:
            continue
        for index, piece in enumerate(split_page(remove_edge_lines(page.text, repeated), settings.chunk_characters)):
            db.add(
                DocumentChunk(
                    document_id=document.id,
                    pdf_page=page.pdf_page,
                    printed_page=page.printed_page,
                    chunk_index=index,
                    language=detect_language(piece),
                    text=piece,
                    index_id=settings.index_id,
                )
            )
    db.flush()
    if not _exists(db, DocumentChunk, document.id):
        raise NoText
    db.commit()


def _embed_chunks(db: Session, document_id: int, embedder: Embedder, batch_size: int) -> None:
    """Commit after each batch, so an interruption loses at most one."""
    name = db.scalar(select(Document.name).where(Document.id == document_id))
    pending = select(DocumentChunk).where(DocumentChunk.document_id == document_id, DocumentChunk.embedding.is_(None))
    budget = get_settings().embedding_tokens_per_minute
    while batch := db.scalars(pending.order_by(DocumentChunk.id).limit(batch_size)).all():
        started = time.monotonic()
        vectors = embedder.embed_documents(name, [chunk.text for chunk in batch])
        for chunk, vector in zip(batch, vectors, strict=True):
            chunk.embedding = vector
        db.commit()
        if budget and len(batch) == batch_size:  # more to come, so stay under the per-minute limit
            tokens = sum(len(chunk.text) for chunk in batch) / 3.5  # a cautious estimate
            time.sleep(max(0.0, 60 * tokens / budget - (time.monotonic() - started)))


def fail_interrupted(db: Session) -> None:
    """Background jobs die with the process, so no unfinished job can still be running at startup."""
    stopped = db.execute(
        update(Document)
        .where(Document.status == DocumentStatus.PROCESSING)
        .values(status=DocumentStatus.FAILED, stage=None, error_code="interrupted")
    ).rowcount
    # An inspection that stopped halfway proved nothing, so it starts again from the beginning.
    stopped += db.execute(
        update(Document)
        .where(
            Document.status.in_((DocumentStatus.QUARANTINED, DocumentStatus.SANITISING)), Document.stage.is_not(None)
        )
        .values(status=DocumentStatus.QUARANTINED, stage=None, error_code="interrupted")
    ).rowcount
    db.commit()
    if stopped:
        log.warning("interrupted documents found", extra={"count": stopped})


def mark_outdated(db: Session) -> None:
    """After a change of embedding model or passage size, old indexes must not look searchable."""
    outdated = select(DocumentChunk.document_id).where(DocumentChunk.index_id.is_distinct_from(get_settings().index_id))
    db.execute(
        update(Document)
        .where(Document.status == DocumentStatus.SEARCHABLE, Document.id.in_(outdated))
        .values(status=DocumentStatus.READY, error_code="index_changed")
        .execution_options(synchronize_session=False)
    )
    db.commit()


def waiting_for_inspection(db: Session) -> list[int]:
    """Quarantined documents that nobody has to decide about. They continue once the scanner answers."""
    return list(
        db.scalars(
            select(Document.id)
            .where(
                Document.status == DocumentStatus.QUARANTINED,
                Document.stage.is_(None),
                or_(Document.error_code.is_(None), Document.error_code.in_(RETRY_BY_ITSELF)),
            )
            .order_by(Document.id)
        )
    )


def retry_quarantined(stop: threading.Event, every_seconds: float) -> None:
    """Runs in its own thread. A missing scanner delays documents, but never lets one through."""
    while not stop.wait(every_seconds):
        try:
            with new_session() as db:
                waiting = waiting_for_inspection(db)
            if waiting:
                get_scanner().version()  # answers only when it is ready
                for document_id in waiting:
                    process_document(document_id)
        except ScanIncomplete:
            continue
        except Exception as exc:
            log.error("automatic retry failed", extra={"error_type": type(exc).__name__})


def chunk_progress(db: Session) -> dict[int, tuple[int, int]]:
    """For each document: chunks embedded with the current settings, and all chunks."""
    current = func.count(DocumentChunk.embedding).filter(DocumentChunk.index_id == get_settings().index_id)
    rows = db.execute(select(DocumentChunk.document_id, current, func.count()).group_by(DocumentChunk.document_id))
    return {document_id: (done, total) for document_id, done, total in rows}


def page_summary(db: Session) -> dict[int, dict]:
    """For each document: pages by method, pages not read, and pages left out."""
    summary: dict[int, dict] = {}
    rows = db.execute(
        select(
            DocumentPage.document_id, DocumentPage.pdf_page, DocumentPage.method, DocumentPage.confirmed_blank,
            DocumentPage.excluded,
        ).order_by(DocumentPage.pdf_page)
    )  # fmt: skip
    for document_id, number, method, blank, excluded in rows:
        entry = summary.setdefault(document_id, {"methods": {}, "unread": [], "excluded": []})
        entry["methods"][method] = entry["methods"].get(method, 0) + 1
        if excluded:
            entry["excluded"].append(number)
        elif method == ExtractionMethod.EMPTY and not blank:
            entry["unread"].append(number)
    return summary


def get_document(db: Session, document_id: int) -> Document:
    document = db.get(Document, document_id)
    if document is None:
        raise AppError(404, "not_found", "The document does not exist.")
    return document


def readable_documents(db: Session) -> list[Document]:
    """Documents used for answers: inspected, open and not superseded. The same for both roles."""
    return list(
        db.scalars(
            select(Document)
            .where(
                Document.status == DocumentStatus.SEARCHABLE,
                Document.classification == Classification.TERBUKA,
                Document.superseded_at.is_(None),
            )
            .order_by(Document.name, Document.id)
        )
    )


def restart(db: Session, document_id: int, actor: User, scope: str) -> Document:
    """continue: finish indexing. inspect: check again. read: also read every page again. unread: only unread pages."""
    document = get_document(db, document_id)
    _refuse_if_busy(document)
    if document.status == DocumentStatus.REJECTED:
        raise AppError(409, "rejected", "A rejected file is deleted, so it cannot be processed again.")
    if document.status == DocumentStatus.REVIEW and scope == "continue":
        raise AppError(409, "needs_review", "An administrator must review this document first.")
    if scope == "continue" and document.approved_at is not None:
        document.status = DocumentStatus.READY
    else:
        document.status = DocumentStatus.QUARANTINED
        document.approved_at = document.approved_by = None
        document.findings = []
    if scope in ("read", "unread"):
        pages = delete(DocumentPage).where(DocumentPage.document_id == document_id)
        if scope == "unread":
            pages = pages.where(DocumentPage.method == ExtractionMethod.EMPTY, DocumentPage.confirmed_blank.is_(False))
        else:
            db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document_id))
        db.execute(pages)
    document.error_code = document.error = None
    audit.record(db, "started_again", scope, document, actor)
    db.commit()
    return document


def review(db: Session, document_id: int, actor: User, decision: str) -> Document:
    """A person decides about suspicious text: approve it, approve without the flagged pages, or reject."""
    document = get_document(db, document_id)
    if document.status != DocumentStatus.REVIEW:
        raise AppError(409, "not_in_review", "This document is not waiting for a review.")
    flagged = sorted({f["page"] for f in document.findings if f["page"]})
    if decision == "reject":
        document.status, document.error_code, document.findings = DocumentStatus.REJECTED, "rejected_by_reviewer", []
        audit.record(db, "review", "rejected", document, actor)
        db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document_id))
        db.execute(delete(DocumentPage).where(DocumentPage.document_id == document_id))
        _forget_quotes(db, document_id)
        db.commit()
        inspection.remove_files(document)
        return document
    excluded = flagged if decision == "exclude_pages" else []
    of_document = DocumentPage.document_id == document_id
    db.execute(update(DocumentPage).where(of_document).values(excluded=DocumentPage.pdf_page.in_(excluded)))
    db.execute(
        delete(DocumentChunk).where(DocumentChunk.document_id == document_id, DocumentChunk.pdf_page.in_(excluded))
    )
    inspection.approve(db, document, actor, decision=decision, excluded_pages=excluded)
    return document


def mark_blank(db: Session, document_id: int, actor: User, pages: list[int]) -> None:
    document = get_document(db, document_id)
    marked = db.scalars(
        update(DocumentPage)
        .where(
            DocumentPage.document_id == document_id,
            DocumentPage.method == ExtractionMethod.EMPTY,
            DocumentPage.pdf_page.in_(pages),
        )
        .values(confirmed_blank=True)
        .returning(DocumentPage.pdf_page)
    ).all()
    audit.record(db, "marked_blank", "saved", document, actor, pages=sorted(marked))
    db.commit()


def update_details(db: Session, document_id: int, actor: User, changes: dict) -> Document:
    document = get_document(db, document_id)
    if "superseded" in changes:
        superseded = changes.pop("superseded")
        if superseded != (document.superseded_at is not None):
            document.superseded_at = datetime.now(UTC) if superseded else None
            audit.record(db, "superseded", "yes" if superseded else "no", document, actor)
    if (new := changes.get("classification")) and new != document.classification:
        audit.record(db, "classification", new, document, actor, before=document.classification)
    edited = [k for k, v in changes.items() if getattr(document, k) != v and k != "classification"]
    for key, value in changes.items():
        setattr(document, key, value)
    if edited:
        audit.record(db, "details_changed", "saved", document, actor, fields=edited)
    db.commit()
    return document


def delete_document(db: Session, document_id: int, actor: User) -> None:
    document = get_document(db, document_id)
    _refuse_if_busy(document)
    audit.record(db, "deleted", "deleted", document, actor, status=document.status)
    _forget_quotes(db, document_id)
    db.delete(document)
    db.commit()
    inspection.remove_files(document)


def _forget_quotes(db: Session, document_id: int) -> None:
    """Saved answers hold passages. The log keeps the question and the answer, but not a deleted document's words."""
    db.execute(
        update(QueryLog)
        .where(QueryLog.details["documents"].contains([document_id]), QueryLog.details.has_key("reply"))
        .values(details=QueryLog.details - "reply")
        .execution_options(synchronize_session=False)
    )


def _refuse_if_busy(document: Document) -> None:
    if document.stage is not None or document.status in BUSY:
        raise AppError(409, "busy", "The document is still being processed. Try again when it finishes.")
