"""Writes exactly one log row for every AI request, whatever happens to it."""

import logging
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict

from sqlalchemy.orm import Session

from app.ai.gemini import AiError
from app.ai.workflow import Trace
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.logging import request_id_var
from app.core.security import AttemptLimiter
from app.database.models import QueryLog, User

log = logging.getLogger("app.queries")
ai_requests = AttemptLimiter(limit=get_settings().ai_requests_per_minute, window_seconds=60)


def check_rate(user: User) -> None:
    if ai_requests.is_blocked(str(user.id)):
        raise AppError(429, "too_many_requests", "You have sent many requests quickly. Wait a minute.")
    ai_requests.record(str(user.id))


@contextmanager
def logged_request(
    db: Session, kind: str, user: User, text: str, model: str, trace: Trace, details: dict
) -> Iterator[QueryLog]:
    """Fill in the yielded entry. If the work fails, it is saved with status "error"."""
    started = time.perf_counter()
    entry = QueryLog(
        kind=kind, user_id=user.id, request_id=request_id_var.get(), question=text, answer="", sources=[],
        status="error", model=model, latency_ms=0, details={},
    )  # fmt: skip
    try:
        yield entry
    except AiError as exc:
        entry.answer = str(exc)
        raise AppError(503, "ai_unavailable", str(exc)) from exc
    finally:
        db.rollback()
        entry.latency_ms = round((time.perf_counter() - started) * 1000)
        entry.details = {**asdict(trace), **details, **(entry.details or {})}
        db.add(entry)
        db.commit()
        log.info("AI request handled", extra={"kind": kind, "status": entry.status, "duration_ms": entry.latency_ms})
