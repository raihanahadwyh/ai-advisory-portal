"""Writes exactly one log row for every AI request, whatever happens to it. Also limits and removes them."""

import csv
import io
import logging
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from datetime import UTC, date, datetime, timedelta, timezone

from sqlalchemy import Select, delete, func, or_, select
from sqlalchemy.orm import Session

from app.ai.gemini import AiError
from app.ai.workflow import Trace
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.logging import request_id_var
from app.core.privacy import mask_identifiers
from app.core.security import AttemptLimiter
from app.database.models import QueryLog, Role, User
from app.services import audit
from app.services.callers import Caller

log = logging.getLogger("app.queries")
MALAYSIA = timezone(timedelta(hours=8))  # no daylight saving, so a fixed offset is exact
EXPORT_LIMIT = 5000
_settings = get_settings()
ai_requests = AttemptLimiter(limit=_settings.ai_requests_per_minute, window_seconds=60)
visitor_requests = AttemptLimiter(limit=_settings.visitor_requests_per_minute, window_seconds=60)
address_requests = AttemptLimiter(limit=_settings.visitor_requests_per_minute_address, window_seconds=60)
recalculations = AttemptLimiter(limit=30, window_seconds=60)


def check_rate(db: Session, caller: Caller) -> None:
    """Visitors have tighter limits, and a shared daily one that keeps AI quota for officers."""
    if caller.user is not None:
        limits = [(ai_requests, str(caller.user.id))]
    else:
        limits = [(visitor_requests, caller.visitor or ""), (address_requests, caller.address)]
    if any(limiter.is_blocked(key) for limiter, key in limits):
        raise AppError(429, "too_many_requests", "You have sent many requests quickly. Wait a minute.")
    if caller.user is None:
        since = datetime.now(UTC) - timedelta(days=1)
        today = select(func.count()).where(
            QueryLog.user_id.is_(None), QueryLog.created_at >= since, QueryLog.model.is_not(None)
        )
        if (db.scalar(today) or 0) >= get_settings().visitor_requests_per_day:
            raise AppError(
                429, "daily_limit", "The public service has reached its limit for today. Try again tomorrow."
            )
    for limiter, key in limits:
        limiter.record(key)


def check_recalculation_rate(caller: Caller) -> None:
    """No AI call is made, so the limit is generous."""
    key = str(caller.user.id) if caller.user else f"{caller.visitor}{caller.address}"
    if recalculations.is_blocked(key):
        raise AppError(429, "too_many_requests", "You have sent many requests quickly. Wait a minute.")
    recalculations.record(key)


@contextmanager
def logged_request(
    db: Session, kind: str, caller: Caller, text: str, model: str | None, trace: Trace, details: dict
) -> Iterator[QueryLog]:
    """Fill in the yielded entry. If the work fails, it is saved with status "error"."""
    started = time.perf_counter()
    entry = QueryLog(
        kind=kind, user_id=caller.user.id if caller.user else None, visitor=None if caller.user else caller.visitor,
        request_id=request_id_var.get(), question=text, answer="", sources=[], status="error", model=model,
        latency_ms=0, details={},
    )  # fmt: skip
    try:
        yield entry
    except AiError as exc:
        entry.answer = str(exc)
        raise AppError(503, "ai_unavailable", str(exc)) from exc
    finally:
        db.rollback()
        entry.answer = mask_identifiers(entry.answer)
        entry.latency_ms = round((time.perf_counter() - started) * 1000)
        entry.details = {**asdict(trace), **details, **(entry.details or {})}
        db.add(entry)
        db.commit()
        log.info("AI request handled", extra={"kind": kind, "status": entry.status, "duration_ms": entry.latency_ms})


def own_entry(db: Session, caller: Caller, reference: str) -> QueryLog:
    """The same reply for "not yours" and "does not exist", so references cannot be tested."""
    entry = db.scalar(select(QueryLog).where(QueryLog.reference == reference))
    if entry is None or not caller.owns(entry):
        raise AppError(404, "not_found", "That request can no longer be continued. Please start again.")
    return entry


def give_feedback(db: Session, caller: Caller, reference: str, helpful: bool) -> None:
    """An unhelpful result goes to the review list."""
    entry = own_entry(db, caller, reference)
    entry.helpful = helpful
    if not helpful and entry.review is None:
        entry.review = "open"
    db.commit()


def set_review(db: Session, actor: User, entry_id: int, state: str | None) -> QueryLog:
    entry = db.get(QueryLog, entry_id)
    if entry is None:
        raise AppError(404, "not_found", "The entry does not exist.")
    entry.review = state
    audit.record(db, "log_review", state or "cleared", None, actor, entry=entry_id)
    db.commit()
    return entry


def filtered(
    text: str | None = None, kind: str | None = None, language: str | None = None, status: str | None = None,
    review: str | None = None, date_from: date | None = None, date_to: date | None = None,
) -> Select:  # fmt: skip
    """Log entries with their account, newest first. Dates are Malaysian calendar days."""
    query = select(QueryLog, User).outerjoin(User, QueryLog.user_id == User.id).order_by(QueryLog.id.desc())
    if text:
        found = f"%{text.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')}%"
        query = query.where(or_(QueryLog.question.ilike(found), QueryLog.answer.ilike(found)))
    for column, value in (
        (QueryLog.kind, kind), (QueryLog.language, language), (QueryLog.status, status), (QueryLog.review, review),
    ):  # fmt: skip
        if value:
            query = query.where(column == value)
    if date_from:
        query = query.where(
            QueryLog.created_at >= datetime(date_from.year, date_from.month, date_from.day, tzinfo=MALAYSIA)
        )
    if date_to:
        end = datetime(date_to.year, date_to.month, date_to.day, tzinfo=MALAYSIA) + timedelta(days=1)
        query = query.where(QueryLog.created_at < end)
    return query


def account_label(user: User | None) -> str:
    """Enough to see patterns without showing who it is."""
    return f"{Role(user.role).value}-{user.id}" if user else "visitor"


def export_csv(db: Session, actor: User, query: Select, filters: dict) -> str:
    """The same rows as on screen. Emails are never included, whatever the screen shows."""
    rows = db.execute(query.limit(EXPORT_LIMIT)).all()
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(
        ["time", "account", "type", "language", "question", "answer", "sources", "status", "helpful", "review", "ms"]
    )
    for entry, user in rows:
        sources = "; ".join(
            f"{s['document']}, PDF p. {s['pdf_page']}" if "document" in s else f"{s['name']} ({s.get('match', '')})"
            for s in entry.sources
        )
        helpful = {True: "yes", False: "no", None: ""}[entry.helpful]
        writer.writerow(
            [_plain(str(v)) for v in (
                entry.created_at.astimezone(MALAYSIA).isoformat(timespec="seconds"), account_label(user), entry.kind,
                entry.language or "", entry.question, entry.answer, sources, entry.status, helpful, entry.review or "",
                entry.latency_ms,
            )]
        )  # fmt: skip
    audit.record(
        db, "log_export", "sent", None, actor, rows=len(rows), filters=sorted(k for k, v in filters.items() if v)
    )
    db.commit()
    return "\ufeff" + out.getvalue()  # Excel needs the mark to read Malay and symbols correctly


def _plain(value: str) -> str:
    """A cell starting like a formula would run when the file is opened in a spreadsheet."""
    return f"'{value}" if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value


def delete_expired(db: Session) -> int:
    limit = datetime.now(UTC) - timedelta(days=get_settings().log_retention_days)
    count = db.execute(delete(QueryLog).where(QueryLog.created_at < limit)).rowcount
    if count:
        audit.record(db, "log_retention", "deleted", None, None, rows=count, days=get_settings().log_retention_days)
    db.commit()
    return count
