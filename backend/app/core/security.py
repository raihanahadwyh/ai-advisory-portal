"""Password hashing, session tokens and the login attempt limit."""

import threading
import time
from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import get_settings

SESSION_COOKIE = "portal_session"
_ALGORITHM = "HS256"
_hasher = PasswordHasher()
# Checked when the email is unknown, so both cases take about the same time.
_DUMMY_HASH = _hasher.hash("no-such-user")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerificationError, InvalidHashError):
        return False


def create_session_token(user_id: int) -> str:
    """The token identifies the user only. The role is read from the database on each request."""
    settings = get_settings()
    now = datetime.now(UTC)
    claims = {"sub": str(user_id), "iat": now, "exp": now + timedelta(minutes=settings.session_minutes)}
    return jwt.encode(claims, settings.jwt_secret.get_secret_value(), algorithm=_ALGORITHM)


def read_session_token(token: str) -> int | None:
    try:
        claims = jwt.decode(
            token,
            get_settings().jwt_secret.get_secret_value(),
            algorithms=[_ALGORITHM],
            options={"require": ["exp", "sub"]},
        )
        return int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError):
        return None


class AttemptLimiter:
    """Counts recent events per key in memory. Suits one backend process only."""

    def __init__(self, limit: int, window_seconds: float):
        self.limit, self.window = limit, window_seconds
        self._events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _recent(self, key: str) -> deque[float]:
        events = self._events[key]
        while events and events[0] <= time.monotonic() - self.window:
            events.popleft()
        return events

    def is_blocked(self, key: str) -> bool:
        with self._lock:
            blocked = len(self._recent(key)) >= self.limit
            if not self._events[key]:
                del self._events[key]
            return blocked

    def record(self, key: str) -> None:
        with self._lock:
            self._recent(key).append(time.monotonic())

    def clear(self, key: str) -> None:
        with self._lock:
            self._events.pop(key, None)


failed_logins: AttemptLimiter = AttemptLimiter(limit=5, window_seconds=300)
