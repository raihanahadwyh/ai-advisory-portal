"""The notice shown once after the first login. The AI features stay closed until the user agrees to it."""

import logging
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.database.models import User

log = logging.getLogger("app.auth")
NOTICE = "2026-12-28"  # change this when the wording changes, and everybody is asked again


def current_version() -> str:
    """The notice names the number of days, so changing LOG_RETENTION_DAYS also makes a new version."""
    return f"{NOTICE}/{get_settings().log_retention_days}d"


def is_needed(user: User) -> bool:
    return user.consent_version != current_version()


def agree(db: Session, user: User, version: str) -> None:
    """The version comes from the page, so nobody agrees to a notice that they have not seen."""
    if version != current_version():
        raise AppError(409, "notice_changed", "The notice has changed. Read it again.")
    user.consent_version, user.consent_at = version, datetime.now(UTC)
    db.commit()
    log.info("notice accepted", extra={"user_id": user.id, "version": version})
