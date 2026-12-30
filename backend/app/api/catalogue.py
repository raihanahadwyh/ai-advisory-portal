"""The product catalogue. Only administrators see and replace it."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy import select

from app.ai.gemini import AiError, Llm, get_llm
from app.api.deps import AdminUser, ConsentedUser, Db, require_admin
from app.csv_import.reader import MAX_BYTES
from app.csv_import.report import Report
from app.database.models import ProductRecord, User
from app.schemas.api import (
    ApproveCatalogueIn,
    CatalogueOut,
    CatalogueProductOut,
    CheckOut,
    DraftOut,
    DraftProductOut,
    IssueOut,
    PurposeOut,
    TwoLanguages,
)
from app.services import catalogue as service
from app.services.query_log import account_label

router = APIRouter(prefix="/api/catalogue", tags=["catalogue"], dependencies=[Depends(require_admin)])


def suggesting_model() -> Llm | None:
    """Without it a catalogue can still be checked, and the administrator chooses the purposes."""
    try:
        return get_llm()
    except AiError:
        return None


def _checked(report: Report) -> CheckOut:
    return CheckOut(
        filename=report.filename, verdict=report.verdict, rows=report.rows, rows_valid=report.rows_valid,
        missing_values=report.missing_values, duplicates=report.duplicates,
        errors=report.count("error"), warnings=report.count("warning"), corrected=report.count("corrected"),
        issues=[
            IssueOut(
                level=i.level, code=i.code, row=i.row, column=i.column, original=i.original,
                problem=TwoLanguages(en=i.problem("en"), ms=i.problem("ms")),
                action=TwoLanguages(en=i.action("en"), ms=i.action("ms")),
            )
            for i in sorted(report.issues, key=lambda i: ("error", "warning", "corrected").index(i.level))[:200]
        ],
    )  # fmt: skip


def _state(db: Db, suggestions: str | None = None) -> CatalogueOut:
    active = service.active_import(db)
    names = service.purposes_in_use(db).purposes
    rows = db.scalars(select(ProductRecord).order_by(ProductRecord.id))
    out = CatalogueOut(
        filename=active.filename if active else None,
        loaded_on=active.created_at if active else None,
        approved_by=account_label(db.get_one(User, active.approved_by)) if active and active.approved_by else None,
        products=[
            CatalogueProductOut(
                id=p.id, name=p.name, category=p.category, use_case=p.use_case, use_case_ms=p.use_case_ms,
                category_ms=p.category_ms,
                purposes=[TwoLanguages(en=names[t].en, ms=names[t].ms) for t in p.primary_tags if t in names],
            )
            for p in rows
        ],
        draft=None,
    )  # fmt: skip
    if found := service.current_draft(db):
        draft, candidate, suggested = found
        available = suggested.also(candidate.purposes).purposes
        new = []
        for line, record in candidate.unknown:
            review = suggested.find(record["use_case"])
            new.append(
                DraftProductOut(
                    row=line, id=record["id"], name=record["name"], use_case=record["use_case"],
                    suggested=review.primary[0] if review else None,
                )
            )  # fmt: skip
        out.draft = DraftOut(
            id=draft.id,
            check=_checked(candidate.report),
            ready_products=len(candidate.products),
            new_products=new,
            purposes=[PurposeOut(key=k, en=p.en, ms=p.ms) for k, p in available.items()],
            suggestions=suggestions,
        )
    return out


@router.get("")
def show(db: Db) -> CatalogueOut:
    return _state(db)


@router.post("/uploads")
def upload(
    db: Db, user: ConsentedUser, file: Annotated[UploadFile, File()],
    llm: Annotated[Llm | None, Depends(suggesting_model)],
) -> CatalogueOut:  # fmt: skip
    """Check a CSV. Nothing changes for users until it is approved."""
    data = file.file.read(MAX_BYTES + 1)
    candidate, outcome = service.upload(db, llm, user, file.filename or "", data)
    out = _state(db, outcome)
    if out.draft is None:
        out.rejected = _checked(candidate.report)
    return out


@router.post("/uploads/{draft_id}/approve")
def approve(draft_id: int, body: ApproveCatalogueIn, db: Db, user: AdminUser) -> CatalogueOut:
    service.approve(db, user, draft_id, body.choices, body.warnings_accepted)
    return _state(db)


@router.delete("/uploads")
def discard(db: Db, user: AdminUser) -> CatalogueOut:
    service.discard(db, user)
    return _state(db)
