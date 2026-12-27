import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import failed_logins, hash_password, verify_password
from app.database.models import Role, User

log = logging.getLogger("app.auth")


def authenticate(db: Session, email: str, password: str) -> User:
    email = email.strip().lower()
    if failed_logins.is_blocked(email):
        log.warning("login blocked: too many attempts")
        raise AppError(429, "too_many_attempts", "Too many failed attempts. Try again in a few minutes.")
    user = db.scalar(select(User).where(User.email == email))
    if not verify_password(password, user.password_hash if user else None):
        failed_logins.record(email)
        log.warning("login failed")
        raise AppError(401, "invalid_login", "The email or password is incorrect.")
    failed_logins.clear(email)
    log.info("login succeeded", extra={"user_id": user.id, "role": user.role})
    return user


def seed_accounts(db: Session, settings: Settings) -> None:
    """Create the configured accounts if missing. Existing accounts are not changed."""
    for email, password, role in (
        (settings.admin_email, settings.admin_password, Role.ADMIN),
        (settings.public_email, settings.public_password, Role.PUBLIC),
        (settings.officer_email, settings.officer_password, Role.OFFICER),
    ):
        if email is None or password is None:
            continue
        email = email.strip().lower()
        if db.scalar(select(User).where(User.email == email)) is None:
            db.add(User(email=email, password_hash=hash_password(password.get_secret_value()), role=role))
            log.info("account created", extra={"role": role.value})
    db.commit()
