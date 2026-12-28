from typing import Annotated

from fastapi import Cookie, Depends
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import SESSION_COOKIE, read_session_token
from app.database.models import Role, User
from app.database.session import get_db
from app.services import consent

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


def require_consent(user: CurrentUser) -> User:
    """For everything that sends the user's words to the AI provider or records them."""
    if consent.is_needed(user):
        raise AppError(403, "consent_needed", "Read and accept the notice first.")
    return user


ConsentedUser = Annotated[User, Depends(require_consent)]
AdminUser = Annotated[User, Depends(require_admin)]
