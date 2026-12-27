from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel
from sqlalchemy import func, select

from app.api.deps import AdminUser, Db, require_admin
from app.schemas.api import LogOut, LogPage, LogReviewIn
from app.services import audit
from app.services.query_log import account_label, export_csv, filtered, set_review

router = APIRouter(prefix="/api/logs", tags=["logs"], dependencies=[Depends(require_admin)])


class Filters(BaseModel):
    text: str | None = None
    kind: Literal["question", "recommendation"] | None = None
    language: Literal["ms", "en"] | None = None
    status: (
        Literal["answered", "not_found", "recommended", "clarifying", "no_match", "refused", "error"] | None
    ) = None  # fmt: skip
    review: Literal["open", "resolved"] | None = None
    date_from: date | None = None
    date_to: date | None = None


class ListOptions(Filters):
    limit: int = Query(default=25, ge=1, le=100)
    offset: int = Query(default=0, ge=0)
    show_accounts: bool = False


@router.get("")
def list_logs(db: Db, user: AdminUser, options: Annotated[ListOptions, Query()]) -> LogPage:
    query = filtered(**options.model_dump(include=set(Filters.model_fields)))
    if options.show_accounts:  # seeing who asked is itself recorded
        audit.record(db, "log_accounts", "shown", None, user)
        db.commit()
    columns = [name for name in LogOut.model_fields if name != "user"]
    items = [
        LogOut(
            user=account.email if options.show_accounts and account else account_label(account),
            **{name: getattr(entry, name) for name in columns},
        )
        for entry, account in db.execute(query.limit(options.limit).offset(options.offset))
    ]
    return LogPage(total=db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0, items=items)


@router.get("/export")
def export(db: Db, user: AdminUser, filters: Annotated[Filters, Query()]) -> Response:
    chosen = filters.model_dump()
    content = export_csv(db, user, filtered(**chosen), chosen)
    return Response(
        content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="query-log.csv"', "Cache-Control": "no-store"},
    )


@router.post("/{entry_id}/review", status_code=204)
def review(entry_id: int, body: LogReviewIn, db: Db, user: AdminUser) -> None:
    set_review(db, user, entry_id, body.review)
