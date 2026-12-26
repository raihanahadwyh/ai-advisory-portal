"""Finds the passages closest in meaning to a question."""

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.ai.language import Language
from app.database.models import Document, DocumentChunk, DocumentStatus

SAME_LANGUAGE, OTHER_LANGUAGE = 6, 4


@dataclass(frozen=True)
class Evidence:
    chunk_id: int
    document_id: int
    document: str
    pdf_page: int
    printed_page: int | None
    text: str
    similarity: float


def search(
    db: Session, vector: Sequence[float], index_id: str, language: Language, min_similarity: float
) -> list[Evidence]:
    """Take the best passages in the user's language, plus some in the other.

    MyDIGITAL exists in both languages. One shared list could fill with two copies
    of the same page; separate lists keep room for other documents.
    """
    same = DocumentChunk.language == language
    found = _nearest(db, vector, index_id, same, SAME_LANGUAGE)
    found += _nearest(db, vector, index_id, or_(~same, DocumentChunk.language.is_(None)), OTHER_LANGUAGE)
    return sorted((e for e in found if e.similarity >= min_similarity), key=lambda e: -e.similarity)


def _nearest(db: Session, vector: Sequence[float], index_id: str, condition, limit: int) -> list[Evidence]:
    distance = DocumentChunk.embedding.cosine_distance(vector)
    rows = db.execute(
        select(DocumentChunk, Document.name, distance)
        .join(Document)
        .where(
            Document.status == DocumentStatus.INDEXED,
            DocumentChunk.index_id == index_id,  # vectors from different models are not comparable
            condition,
        )
        .order_by(distance, DocumentChunk.id)
        .limit(limit)
    )
    return [
        Evidence(c.id, c.document_id, name, c.pdf_page, c.printed_page, c.text, round(1 - d, 4)) for c, name, d in rows
    ]
