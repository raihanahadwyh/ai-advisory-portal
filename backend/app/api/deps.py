from typing import Annotated

from fastapi import Cookie, Depends, Header, Response
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import SESSION_COOKIE, read_session_token
from app.database.models import Role, User
from app.database.session import get_db
from app.services.callers import VISITOR_COOKIE, Caller, new_visitor_token, visitor_id

Db = Annotated[Session, Depends(get_db)]


def optional_user(db: Db, token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None) -> User | None:
    user_id = read_session_token(token) if token else None
    return db.get(User, user_id) if user_id is not None else None


def current_user(user: Annotated[User | None, Depends(optional_user)]) -> User:
    if user is None:
        raise AppError(401, "not_signed_in", "Sign in to continue.")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def require_officer(user: CurrentUser) -> User:
    if user.role not in (Role.OFFICER, Role.ADMIN):
        raise AppError(403, "forbidden", "Only officers can do this.")
    return user


def require_admin(user: CurrentUser) -> User:
    if user.role != Role.ADMIN:
        raise AppError(403, "forbidden", "Only administrators can do this.")
    return user


OfficerUser = Annotated[User, Depends(require_officer)]
AdminUser = Annotated[User, Depends(require_admin)]


def signed_in_caller(user: CurrentUser) -> Caller:
    return Caller(user=user)


def any_caller(
    response: Response,
    user: Annotated[User | None, Depends(optional_user)],
    token: Annotated[str | None, Cookie(alias=VISITOR_COOKIE)] = None,
    address: Annotated[str, Header(alias="x-portal-client", include_in_schema=False)] = "",
) -> Caller:
    """For the public service. A visitor gets a random cookie, so only the same browser can continue a request.

    The address header is set by the Nuxt server, which replaces anything the browser sent.
    """
    if user is not None:
        return Caller(user=user)
    if token is None or not 20 <= len(token) <= 100:
        token = new_visitor_token()
        response.set_cookie(
            VISITOR_COOKIE, token, httponly=True, samesite="strict", secure=get_settings().app_env == "production"
        )  # no expiry date: it ends with the browser session
    return Caller(visitor=visitor_id(token), address=address[:64])


SignedInCaller = Annotated[Caller, Depends(signed_in_caller)]
AnyCaller = Annotated[Caller, Depends(any_caller)]
