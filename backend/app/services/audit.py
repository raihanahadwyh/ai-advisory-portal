"""Records what was done to documents and the log, and by whom. Never pass document text or questions."""

import logging

from sqlalchemy.orm import Session

from app.database.models import AuditEvent, Document, User

log = logging.getLogger("app.audit")


def record(
    db: Session, event: str, outcome: str, document: Document | None = None, actor: User | None = None, **details
) -> None:
    """Added to the caller's transaction, so the action and its record are saved together."""
    db.add(
        AuditEvent(
            actor_id=actor.id if actor else None,
            document_id=document.id if document else None,
            sha256=document.sha256 if document else None,
            event=event,
            outcome=outcome,
            details=details,
        )
    )
    log.info("audit", extra={"event": event, "outcome": outcome, "document_id": document.id if document else None})
