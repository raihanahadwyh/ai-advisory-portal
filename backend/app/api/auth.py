from fastapi import APIRouter, Response

from app.api.deps import CurrentUser, Db
from app.core.config import get_settings
from app.core.security import SESSION_COOKIE, create_session_token
from app.database.models import User
from app.schemas.api import ConsentIn, LoginRequest, UserOut
from app.services import consent
from app.services.users import authenticate

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _out(user: User) -> UserOut:
    needed = consent.is_needed(user)
    return UserOut(email=user.email, role=user.role, notice=consent.current_version() if needed else None)


@router.post("/login")
def login(body: LoginRequest, response: Response, db: Db) -> UserOut:
    user = authenticate(db, body.email, body.password)
    settings = get_settings()
    # HttpOnly: page scripts cannot read it. SameSite=Strict: other sites cannot send it.
    response.set_cookie(
        SESSION_COOKIE,
        create_session_token(user.id),
        max_age=settings.session_minutes * 60,
        httponly=True,
        samesite="strict",
        secure=settings.app_env == "production",
    )
    return _out(user)


@router.post("/logout", status_code=204)
def logout(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, httponly=True, samesite="strict")


@router.get("/me")
def me(user: CurrentUser) -> UserOut:
    return _out(user)


@router.post("/consent")
def agree(body: ConsentIn, user: CurrentUser, db: Db) -> UserOut:
    consent.agree(db, user, body.version)
    return _out(user)
