"""Document management.

Only administrators manage documents. Two routes are for both roles, because everyone must be able to
choose documents and check a citation: the list of searchable documents, and the file itself.
"""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select

from app.api.deps import AdminUser, CurrentUser, Db, require_admin
from app.core.errors import AppError
from app.database.models import (
    AuditEvent,
    Document,
    DocumentPage,
    ExtractionMethod,
    User,
)
from app.schemas.api import (
    AuditOut,
    BlankPagesIn,
    DocumentChanges,
    DocumentOut,
    FindingOut,
    PageOut,
    RestartIn,
    ReviewIn,
    SearchableOut,
)
from app.services import documents as service
from app.services.inspection import readable_path
from app.services.query_log import account_label
from app.services.questions import reference

router = APIRouter(prefix="/api/documents", tags=["documents"])
ADMIN = [Depends(require_admin)]


def _out(db: Db, documents: list[Document]) -> list[DocumentOut]:
    progress, pages = service.chunk_progress(db), service.page_summary(db)
    people = {u.id: account_label(u) for u in db.scalars(select(User))}
    result = []
    for document in documents:
        stored = {name: getattr(document, name) for name in DocumentOut.model_fields if hasattr(document, name)}
        out = DocumentOut.model_validate({**stored, "uploaded_by": people[document.uploaded_by]})
        summary = pages.get(document.id, {"methods": {}, "unread": [], "excluded": []})
        out.pages_by_method = {ExtractionMethod(m): n for m, n in summary["methods"].items()}
        out.unread_pages, out.excluded_pages = summary["unread"], summary["excluded"]
        out.chunks_indexed, out.chunks_total = progress.get(document.id, (0, 0))
        result.append(out)
    return result


@router.post("", status_code=202)
def upload(
    db: Db,
    user: AdminUser,
    background: BackgroundTasks,
    file: Annotated[UploadFile, File()],
    name: Annotated[str | None, Form(max_length=200)] = None,
    confirmed_open: Annotated[bool, Form()] = False,
    issuer: Annotated[str | None, Form(max_length=200)] = None,
    version: Annotated[str | None, Form(max_length=50)] = None,
) -> DocumentOut:
    # The portal cannot recognise a classification by itself, so a person must confirm it.
    if not confirmed_open:
        raise AppError(422, "not_confirmed_open", "Confirm that the document is Terbuka (open).")
    document = service.store_upload(db, file.file, file.filename or "", name, user, issuer, version)
    background.add_task(service.process_document, document.id)
    return _out(db, [document])[0]


@router.get("")
def list_all(db: Db, user: AdminUser) -> list[DocumentOut]:
    return _out(db, list(db.scalars(select(Document).order_by(Document.created_at.desc(), Document.id.desc()))))


@router.get("/searchable")
def searchable(db: Db, user: CurrentUser) -> list[SearchableOut]:
    return [
        SearchableOut(**reference(d).model_dump(), example=service.official_details(d.sha256).get("example"))
        for d in service.readable_documents(db)
    ]


@router.get("/{document_id}/file")
def open_file(document_id: int, db: Db, user: CurrentUser) -> FileResponse:
    """The inspected PDF, for checking a citation. One that is not searchable looks like a missing one."""
    document = next((d for d in service.readable_documents(db) if d.id == document_id), None)
    if document is None or not (path := readable_path(document)).is_file():
        raise AppError(404, "not_found", "The document does not exist.")
    return FileResponse(
        path, media_type="application/pdf", filename=f"document-{document.id}.pdf", content_disposition_type="inline",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"},
    )  # fmt: skip


@router.get("/{document_id}/pages", dependencies=ADMIN)
def pages(document_id: int, db: Db) -> list[PageOut]:
    service.get_document(db, document_id)
    rows = db.scalars(
        select(DocumentPage).where(DocumentPage.document_id == document_id).order_by(DocumentPage.pdf_page)
    )
    return [PageOut.model_validate(row, from_attributes=True) for row in rows]


@router.get("/{document_id}/findings", dependencies=ADMIN)
def findings(document_id: int, db: Db) -> list[FindingOut]:
    """Suspicious text waiting for a review. The interface shows it as plain text."""
    return [FindingOut.model_validate(f) for f in service.get_document(db, document_id).findings]


@router.get("/{document_id}/history", dependencies=ADMIN)
def history(document_id: int, db: Db) -> list[AuditOut]:
    rows = db.execute(
        select(AuditEvent, User).outerjoin(User, AuditEvent.actor_id == User.id)
        .where(AuditEvent.document_id == document_id).order_by(AuditEvent.id)
    )  # fmt: skip
    return [
        AuditOut(created_at=e.created_at, actor=account_label(u) if u else "system", event=e.event, outcome=e.outcome,
                 details=e.details)
        for e, u in rows
    ]  # fmt: skip


@router.post("/{document_id}/process", status_code=202)
def process_again(
    document_id: int, db: Db, user: AdminUser, background: BackgroundTasks, body: RestartIn | None = None
) -> DocumentOut:
    document = service.restart(db, document_id, user, (body or RestartIn()).scope)
    background.add_task(service.process_document, document_id)
    return _out(db, [document])[0]


@router.post("/{document_id}/review", status_code=202)
def review(document_id: int, body: ReviewIn, db: Db, user: AdminUser, background: BackgroundTasks) -> DocumentOut:
    document = service.review(db, document_id, user, body.decision)
    background.add_task(service.process_document, document_id)
    return _out(db, [document])[0]


@router.post("/{document_id}/blank-pages")
def mark_blank(document_id: int, body: BlankPagesIn, db: Db, user: AdminUser) -> DocumentOut:
    service.mark_blank(db, document_id, user, body.pages)
    return _out(db, [service.get_document(db, document_id)])[0]


@router.patch("/{document_id}")
def change(
    document_id: int, body: DocumentChanges, db: Db, user: AdminUser, background: BackgroundTasks
) -> DocumentOut:
    changes = {
        k: v for k, v in body.model_dump(exclude_unset=True).items() if v is not None or k in ("issuer", "version")
    }
    document = service.update_details(db, document_id, user, changes)
    if "classification" in changes:  # a document confirmed as open may now be indexed
        background.add_task(service.process_document, document_id)
    return _out(db, [document])[0]


@router.delete("/{document_id}", status_code=204)
def remove(document_id: int, db: Db, user: AdminUser) -> None:
    service.delete_document(db, document_id, user)
