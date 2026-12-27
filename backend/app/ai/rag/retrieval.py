"""Finds the passages closest in meaning to a question, among documents that the reader may see."""

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.ai.ingestion import injection
from app.ai.language import Language
from app.database.models import Document, DocumentChunk, DocumentStatus

SAME_LANGUAGE, OTHER_LANGUAGE, OTHER_DOCUMENTS = 6, 4, 3


@dataclass(frozen=True)
class Evidence:
    chunk_id: int
    document_id: int
    document: str
    pdf_page: int
    printed_page: int | None
    text: str
    similarity: float


@dataclass(frozen=True)
class Scope:
    """The documents that may be searched. Built from the reader's role, never from the request alone."""

    document_ids: tuple[int, ...]
    index_id: str
    min_similarity: float


def search(db: Session, vector: Sequence[float], language: Language, scope: Scope) -> list[Evidence]:
    """Take the best passages in the user's language, some in the other, and the best of any document left out.

    MyDIGITAL exists in both languages. One shared list could fill with two copies of the same page.
    One document could also fill every place and hide that another one covers the subject.
    """
    same = DocumentChunk.language == language
    found = _nearest(db, vector, scope, same, SAME_LANGUAGE)
    found += _nearest(db, vector, scope, or_(~same, DocumentChunk.language.is_(None)), OTHER_LANGUAGE)
    missing = set(scope.document_ids) - {e.document_id for e in found if e.similarity >= scope.min_similarity}
    others = [e for d in missing for e in _nearest(db, vector, scope, DocumentChunk.document_id == d, 1)]
    found += sorted(others, key=lambda e: -e.similarity)[:OTHER_DOCUMENTS]
    unique = {e.chunk_id: e for e in found if e.similarity >= scope.min_similarity}
    return sorted(unique.values(), key=lambda e: (-e.similarity, e.chunk_id))


def drop_orders(db: Session, evidence: list[Evidence]) -> tuple[list[Evidence], int]:
    """A second look, just before the model reads. Text that gives orders passes only if a person approved it."""
    suspects = [e for e in evidence if injection.find(e.text)]
    if not suspects:
        return evidence, 0
    ids = {e.document_id for e in suspects}
    reviewed = set(db.scalars(select(Document.id).where(Document.id.in_(ids), Document.approved_by.is_not(None))))
    dropped = {e.chunk_id for e in suspects if e.document_id not in reviewed}
    return [e for e in evidence if e.chunk_id not in dropped], len(dropped)


def _nearest(db: Session, vector: Sequence[float], scope: Scope, condition, limit: int) -> list[Evidence]:
    distance = DocumentChunk.embedding.cosine_distance(vector)
    rows = db.execute(
        select(DocumentChunk, Document.name, distance)
        .join(Document)
        .where(
            Document.status == DocumentStatus.SEARCHABLE,
            Document.approved_at.is_not(None),
            Document.superseded_at.is_(None),
            Document.id.in_(scope.document_ids),
            DocumentChunk.index_id == scope.index_id,  # vectors from different models are not comparable
            condition,
        )
        .order_by(distance, DocumentChunk.id)
        .limit(limit)
    )
    return [
        Evidence(c.id, c.document_id, name, c.pdf_page, c.printed_page, c.text, round(1 - d, 4)) for c, name, d in rows
    ]
