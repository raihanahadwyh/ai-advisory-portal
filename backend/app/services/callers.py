"""Who is making a request: a signed-in account, or a visitor known only by a random cookie."""

import hashlib
import secrets
from dataclasses import dataclass

from app.database.models import ALLOWED_CLASSIFICATIONS, Classification, QueryLog, Role, User

VISITOR_COOKIE = "portal_visitor"


@dataclass(frozen=True)
class Caller:
    user: User | None = None
    visitor: str | None = None  # hash of the cookie, so the log cannot be used to imitate a visitor
    address: str = ""  # used for rate limits only, never stored

    @property
    def classifications(self) -> tuple[Classification, ...]:
        return ALLOWED_CLASSIFICATIONS[Role(self.user.role)] if self.user else ()

    def owns(self, entry: QueryLog) -> bool:
        if self.user is not None:
            return entry.user_id == self.user.id
        return entry.user_id is None and self.visitor is not None and entry.visitor == self.visitor


def new_visitor_token() -> str:
    return secrets.token_urlsafe(24)


def visitor_id(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
