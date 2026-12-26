"""Storing, processing and removing documents."""

import hashlib
import logging
import re
import uuid
from pathlib import Path
from typing import BinaryIO

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai.rag.extraction import PdfError, assign_printed_pages, count_pages, extract_pages
from app.ai.rag.ocr import OcrEngine, TesseractEngine
from app.core.config import get_settings
from app.core.errors import AppError
from app.database.models import Document, DocumentPage, DocumentStatus, User
from app.database.session import new_session

log = logging.getLogger("app.documents")
_BLOCK = 1024 * 1024


def store_upload(db: Session, stream: BinaryIO, filename: str, name: str | None, user: User) -> Document:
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
            raise AppError(409, "duplicate", f'This file is already stored as "{duplicate.name}".')
        try:
            pages = count_pages(path)
        except PdfError as exc:
            raise AppError(422, "unreadable_pdf", str(exc)) from exc
        if not 0 < pages <= settings.max_pages:
            raise AppError(422, "page_limit", f"The PDF must have between 1 and {settings.max_pages} pages.")
        document = Document(
            name=(name or "").strip()[:200] or name_from_filename(filename),
            original_filename=filename,
            storage_name=storage_name,
            sha256=digest,
            size_bytes=size,
            page_count=pages,
            status=DocumentStatus.UPLOADED,
            uploaded_by=user.id,
        )
        db.add(document)
        try:
            db.commit()
        except IntegrityError as exc:  # the same file arrived twice at once
            raise AppError(409, "duplicate", "This file is already stored.") from exc
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    log.info("document stored", extra={"document_id": document.id, "pages": pages, "size_bytes": size})
    return document


def _write(stream: BinaryIO, path: Path, max_mb: int) -> tuple[int, str]:
    size, digest = 0, hashlib.sha256()
    with path.open("wb") as target:
        while block := stream.read(_BLOCK):
            if size == 0 and not block.startswith(b"%PDF-"):
                raise AppError(415, "not_a_pdf", "The file is not a PDF.")
            size += len(block)
            if size > max_mb * _BLOCK:
                raise AppError(413, "too_large", f"The file is larger than {max_mb} MB.")
            digest.update(block)
            target.write(block)
    if size == 0:
        raise AppError(415, "not_a_pdf", "The file is empty.")
    return size, digest.hexdigest()


def name_from_filename(filename: str) -> str:
    return re.sub(r"[_\s]+", " ", Path(filename).stem).strip()[:200] or "Untitled document"


def process_document(document_id: int, ocr: OcrEngine | None = None) -> None:
    """Background job. Pages are saved in one transaction, so a failure leaves none behind."""
    settings = get_settings()
    ocr = ocr or TesseractEngine(settings.ocr_languages, settings.ocr_timeout_seconds)
    with new_session() as db:
        # Claim the document in one statement, so two jobs cannot process it together.
        claimed = db.execute(
            update(Document)
            .where(Document.id == document_id, Document.status == DocumentStatus.UPLOADED)
            .values(status=DocumentStatus.PROCESSING, error=None, warning=None)
        ).rowcount
        db.commit()
        if not claimed:
            return
        document = db.get_one(Document, document_id)
        try:
            pages = list(
                extract_pages(
                    settings.storage_dir / document.storage_name,
                    ocr,
                    min_characters=settings.ocr_min_characters,
                    min_confidence=settings.ocr_min_confidence,
                    dpi=settings.ocr_dpi,
                )
            )
            assign_printed_pages(pages)
            db.execute(delete(DocumentPage).where(DocumentPage.document_id == document_id))
            db.add_all(
                DocumentPage(
                    document_id=document_id,
                    pdf_page=p.pdf_page,
                    printed_page=p.printed_page,
                    text=p.text,
                    method=p.method,
                    ocr_confidence=p.ocr_confidence,
                )
                for p in pages
            )
            if failed := [p for p in pages if p.ocr_error]:
                document.warning = f"OCR failed on {len(failed)} page(s): {failed[0].ocr_error}."
            document.status = DocumentStatus.EXTRACTED
            db.commit()
            log.info("document extracted", extra={"document_id": document_id, "pages": len(pages)})
        except Exception as exc:
            db.rollback()
            log.exception("document processing failed", extra={"document_id": document_id})
            message = str(exc) if isinstance(exc, PdfError) else "Processing failed. See the server log."
            db.execute(
                update(Document).where(Document.id == document_id).values(status=DocumentStatus.FAILED, error=message)
            )
            db.commit()


def fail_interrupted(db: Session) -> None:
    """Background jobs die with the process, so no unfinished job can still be running at startup."""
    count = db.execute(
        update(Document)
        .where(Document.status.in_([DocumentStatus.UPLOADED, DocumentStatus.PROCESSING]))
        .values(status=DocumentStatus.FAILED, error="Interrupted by a restart. Process it again.")
    ).rowcount
    db.commit()
    if count:
        log.warning("interrupted documents marked as failed", extra={"count": count})


def list_documents(db: Session) -> list[tuple[Document, dict[str, int]]]:
    documents = db.scalars(select(Document).order_by(Document.created_at.desc(), Document.id.desc())).all()
    rows = db.execute(
        select(DocumentPage.document_id, DocumentPage.method, func.count()).group_by(
            DocumentPage.document_id, DocumentPage.method
        )
    )
    counts: dict[int, dict[str, int]] = {}
    for document_id, method, count in rows:
        counts.setdefault(document_id, {})[method] = count
    return [(d, counts.get(d.id, {})) for d in documents]


def get_document(db: Session, document_id: int) -> Document:
    document = db.get(Document, document_id)
    if document is None:
        raise AppError(404, "not_found", "The document does not exist.")
    return document


def reset_for_processing(db: Session, document_id: int) -> Document:
    document = get_document(db, document_id)
    _refuse_if_busy(document)
    document.status, document.error = DocumentStatus.UPLOADED, None
    db.commit()
    return document


def delete_document(db: Session, document_id: int) -> None:
    document = get_document(db, document_id)
    _refuse_if_busy(document)
    path = get_settings().storage_dir / document.storage_name
    db.delete(document)
    db.commit()
    path.unlink(missing_ok=True)
    log.info("document deleted", extra={"document_id": document_id})


def _refuse_if_busy(document: Document) -> None:
    if document.status in (DocumentStatus.UPLOADED, DocumentStatus.PROCESSING):
        raise AppError(409, "busy", "The document is still being processed. Try again when it finishes.")
