from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select

from app.api.deps import Db, require_admin
from app.database.models import QueryLog, User
from app.schemas.api import LogOut, LogPage

router = APIRouter(prefix="/api/logs", tags=["logs"], dependencies=[Depends(require_admin)])


@router.get("")
def list_logs(
    db: Db, limit: Annotated[int, Query(ge=1, le=100)] = 25, offset: Annotated[int, Query(ge=0)] = 0
) -> LogPage:
    rows = db.execute(select(QueryLog, User.email).join(User).order_by(QueryLog.id.desc()).limit(limit).offset(offset))
    columns = [name for name in LogOut.model_fields if name != "user"]
    items = [LogOut(user=email, **{name: getattr(entry, name) for name in columns}) for entry, email in rows]
    return LogPage(total=db.scalar(select(func.count()).select_from(QueryLog)) or 0, items=items)
