"""Document management. Every route here requires an administrator."""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, UploadFile
from sqlalchemy import select

from app.api.deps import AdminUser, Db, require_admin
from app.database.models import Document, DocumentPage, ExtractionMethod
from app.schemas.api import DocumentOut, PageOut
from app.services import documents as service

router = APIRouter(prefix="/api/documents", tags=["documents"], dependencies=[Depends(require_admin)])


def _out(
    document: Document, pages_by_method: dict[str, int] | None = None, progress: tuple[int, int] = (0, 0)
) -> DocumentOut:
    out = DocumentOut.model_validate(document)
    out.pages_by_method = {ExtractionMethod(method): n for method, n in (pages_by_method or {}).items()}
    out.chunks_indexed, out.chunks_total = progress
    return out


@router.post("", status_code=202)
def upload(
    db: Db,
    user: AdminUser,
    background: BackgroundTasks,
    file: Annotated[UploadFile, File()],
    name: Annotated[str | None, Form(max_length=200)] = None,
) -> DocumentOut:
    document = service.store_upload(db, file.file, file.filename or "", name, user)
    background.add_task(service.process_document, document.id)
    return _out(document)


@router.get("")
def list_all(db: Db) -> list[DocumentOut]:
    progress = service.chunk_progress(db)
    return [_out(d, counts, progress.get(d.id, (0, 0))) for d, counts in service.list_documents(db)]


@router.get("/{document_id}/pages")
def pages(document_id: int, db: Db) -> list[PageOut]:
    service.get_document(db, document_id)
    rows = db.scalars(
        select(DocumentPage).where(DocumentPage.document_id == document_id).order_by(DocumentPage.pdf_page)
    )
    return [PageOut.model_validate(row, from_attributes=True) for row in rows]


@router.post("/{document_id}/process", status_code=202)
def process_again(document_id: int, db: Db, background: BackgroundTasks) -> DocumentOut:
    document = service.reset_for_processing(db, document_id)
    background.add_task(service.process_document, document_id)
    return _out(document)


@router.delete("/{document_id}", status_code=204)
def remove(document_id: int, db: Db) -> None:
    service.delete_document(db, document_id)
