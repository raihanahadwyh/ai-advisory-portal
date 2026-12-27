from typing import Annotated

from fastapi import Cookie, Depends
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import SESSION_COOKIE, read_session_token
from app.database.models import Role, User
from app.database.session import get_db

Db = Annotated[Session, Depends(get_db)]


def current_user(db: Db, token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None) -> User:
    """The cookie only says who it is. The account, and so the role, is read from the database every time."""
    user_id = read_session_token(token) if token else None
    user = db.get(User, user_id) if user_id is not None else None
    if user is None:
        raise AppError(401, "not_signed_in", "Sign in to continue.")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def require_admin(user: CurrentUser) -> User:
    if user.role != Role.ADMIN:
        raise AppError(403, "forbidden", "Only administrators can do this.")
    return user


AdminUser = Annotated[User, Depends(require_admin)]
