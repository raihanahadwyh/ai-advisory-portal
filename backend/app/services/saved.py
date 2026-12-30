"""An earlier result for exactly the same request, used only when no AI model answers.

Nothing here is written in advance. It is a real result from the log, and the page shows its date.
"""

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.rag import prompts
from app.ai.recommender.purposes import current
from app.ai.recommender.ranking import Needs
from app.database.models import Document, DocumentChunk, QueryLog
from app.schemas.api import AnswerOut

NEWEST = 5  # how many earlier entries to look at


def _same_request(db: Session, kind: str, text: str, *statuses: str) -> list[QueryLog]:
    """The text is masked in the log, so it must be masked here too. Capital letters do not matter."""
    return list(
        db.scalars(
            select(QueryLog)
            .where(
                QueryLog.kind == kind,
                func.lower(QueryLog.question) == text.lower(),
                QueryLog.status.in_(statuses),
                QueryLog.parent_id.is_(None),
            )
            .order_by(QueryLog.id.desc())
            .limit(NEWEST)
        )
    )


def answer(db: Session, question: str, documents: list[Document]) -> AnswerOut | None:
    """Only if the same documents were searched and every quoted passage is still there."""
    names = {d.id: d.name for d in documents}
    for entry in _same_request(db, "question", question, "answered"):
        details = entry.details
        if (
            "reply" not in details
            or details.get("prompt_version") != prompts.VERSION
            or set(details.get("documents", [])) != set(names)
        ):
            continue
        reply = AnswerOut.model_validate(details["reply"])
        if all(_still_there(db, c.document_id, c.pdf_page, p.text) for c in reply.citations for p in c.passages):
            for citation in reply.citations:
                citation.document = names[citation.document_id]  # it may have been renamed
            reply.saved_at = entry.created_at
            return reply
    return None


def _still_there(db: Session, document_id: int, pdf_page: int, text: str) -> bool:
    found = select(DocumentChunk.id).where(
        DocumentChunk.document_id == document_id, DocumentChunk.pdf_page == pdf_page, DocumentChunk.text == text
    )
    return db.scalar(found.limit(1)) is not None


def understanding(db: Session, need: str) -> tuple[Needs, dict, str, datetime] | None:
    """How the same need was read before. The products are ranked again, so the result is never old."""
    for entry in _same_request(db, "recommendation", need, "recommended", "no_match"):
        details = entry.details
        if "needs" in details and "saved_from" not in details:
            needs = Needs.model_validate(details["needs"])
            if not set(needs.tags) <= set(current().purposes):
                continue  # it was read for another catalogue
            return needs, details.get("basis", {}), entry.language, entry.created_at
    return None
