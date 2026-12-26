"""Storing, processing and removing documents."""

import hashlib
import logging
import re
import time
import uuid
from pathlib import Path
from typing import BinaryIO

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai.gemini import AiError, Embedder, get_embedder
from app.ai.language import detect_language
from app.ai.rag.chunking import remove_edge_lines, repeated_edge_lines, split_page
from app.ai.rag.extraction import PdfError, assign_printed_pages, count_pages, extract_pages
from app.ai.rag.ocr import OcrEngine, TesseractEngine
from app.core.config import get_settings
from app.core.errors import AppError
from app.database.models import Document, DocumentChunk, DocumentPage, DocumentStatus, User
from app.database.session import new_session

log = logging.getLogger("app.documents")
_BLOCK = 1024 * 1024
BUSY = (DocumentStatus.UPLOADED, DocumentStatus.PROCESSING, DocumentStatus.INDEXING)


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


def process_document(document_id: int, ocr: OcrEngine | None = None, embedder: Embedder | None = None) -> None:
    """Background job: extract pages, cut chunks, embed them. Finished steps are kept, so a retry continues."""
    settings = get_settings()
    with new_session() as db:
        # Claim the document in one statement, so two jobs cannot process it together.
        claimed = db.execute(
            update(Document)
            .where(Document.id == document_id, Document.status == DocumentStatus.UPLOADED)
            .values(status=DocumentStatus.PROCESSING, error=None)
        ).rowcount
        db.commit()
        if not claimed:
            return
        document = db.get_one(Document, document_id)
        try:
            if not _exists(db, DocumentPage, document_id):
                _extract(db, document, ocr or TesseractEngine(settings.ocr_languages, settings.ocr_timeout_seconds))
            _drop_outdated_chunks(db, document_id)
            if not _exists(db, DocumentChunk, document_id):
                _create_chunks(db, document)
            if embedder is None and settings.gemini_api_key is None:
                document.status, document.error = DocumentStatus.EXTRACTED, "Set GEMINI_API_KEY to make it searchable."
            else:
                document.status = DocumentStatus.INDEXING
                db.commit()
                _embed_chunks(db, document_id, embedder or get_embedder(), settings.embedding_batch_size)
                document.status = DocumentStatus.INDEXED
            db.commit()
            log.info("document processed", extra={"document_id": document_id, "status": str(document.status)})
        except Exception as exc:
            db.rollback()
            if isinstance(exc, AiError):  # expected, and already logged
                message = f"Indexing stopped: {exc} Finished parts are kept; process it again to continue."
            else:
                log.exception("document processing failed", extra={"document_id": document_id})
                message = str(exc) if isinstance(exc, PdfError) else "Processing failed. See the server log."
            db.execute(
                update(Document).where(Document.id == document_id).values(status=DocumentStatus.FAILED, error=message)
            )
            db.commit()


def _exists(db: Session, model: type[DocumentPage] | type[DocumentChunk], document_id: int) -> bool:
    return db.scalar(select(model.id).where(model.document_id == document_id).limit(1)) is not None


def _extract(db: Session, document: Document, ocr: OcrEngine) -> None:
    """Save all pages in one transaction, so a failure leaves none behind."""
    settings = get_settings()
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
    db.add_all(
        DocumentPage(
            document_id=document.id,
            pdf_page=p.pdf_page,
            printed_page=p.printed_page,
            text=p.text,
            method=p.method,
            ocr_confidence=p.ocr_confidence,
        )
        for p in pages
    )
    failed = [p for p in pages if p.ocr_error]
    document.warning = f"OCR failed on {len(failed)} page(s): {failed[0].ocr_error}." if failed else None
    db.commit()


def _drop_outdated_chunks(db: Session, document_id: int) -> None:
    """Passages made with other settings cannot be mixed with new ones. Page text is kept, so OCR is not repeated."""
    chunks = DocumentChunk.document_id == document_id
    outdated = DocumentChunk.index_id.is_distinct_from(get_settings().index_id)
    if db.scalar(select(DocumentChunk.id).where(chunks, outdated).limit(1)) is not None:
        db.execute(delete(DocumentChunk).where(chunks))
        db.commit()


def _create_chunks(db: Session, document: Document) -> None:
    settings = get_settings()
    pages = db.scalars(
        select(DocumentPage).where(DocumentPage.document_id == document.id).order_by(DocumentPage.pdf_page)
    ).all()
    repeated = repeated_edge_lines([page.text for page in pages])
    for page in pages:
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
        raise PdfError("No readable text was found in this document.")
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
    count = db.execute(
        update(Document)
        .where(Document.status.in_(BUSY))
        .values(status=DocumentStatus.FAILED, error="Interrupted by a restart. Process it again.")
    ).rowcount
    db.commit()
    if count:
        log.warning("interrupted documents marked as failed", extra={"count": count})


def mark_outdated(db: Session) -> None:
    """After a change of embedding model or passage size, old indexes must not look searchable."""
    outdated = select(DocumentChunk.document_id).where(DocumentChunk.index_id.is_distinct_from(get_settings().index_id))
    db.execute(
        update(Document)
        .where(Document.status == DocumentStatus.INDEXED, Document.id.in_(outdated))
        .values(status=DocumentStatus.EXTRACTED, error="The index settings changed. Continue to index it again.")
        .execution_options(synchronize_session=False)
    )
    db.commit()


def chunk_progress(db: Session) -> dict[int, tuple[int, int]]:
    """For each document: chunks embedded with the current settings, and all chunks."""
    current = func.count(DocumentChunk.embedding).filter(DocumentChunk.index_id == get_settings().index_id)
    rows = db.execute(select(DocumentChunk.document_id, current, func.count()).group_by(DocumentChunk.document_id))
    return {document_id: (done, total) for document_id, done, total in rows}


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
    if document.status == DocumentStatus.INDEXED:  # nothing left to continue, so start over
        db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document_id))
        db.execute(delete(DocumentPage).where(DocumentPage.document_id == document_id))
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
    if document.status in BUSY:
        raise AppError(409, "busy", "The document is still being processed. Try again when it finishes.")
