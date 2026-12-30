"""Finds the passages for a question, by meaning and by exact words, among documents that the reader may see."""

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.ai.ingestion import injection
from app.ai.language import Language
from app.database.models import Document, DocumentChunk, DocumentStatus

SAME_LANGUAGE, OTHER_LANGUAGE, OTHER_DOCUMENTS = 6, 4, 3
EXACT_WORDS = 3
_MOST_WORDS = 20  # looked up for one question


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


def search(
    db: Session, vector: Sequence[float], language: Language, scope: Scope, question: str = ""
) -> list[Evidence]:
    """Take the best passages in the user's language, some in the other, and the best of any document left out.

    MyDIGITAL exists in both languages. One shared list could fill with two copies of the same page.
    One document could also fill every place and hide that another one covers the subject.
    A page that lists many targets is not close in meaning to a question about one of them, so words are compared too.
    """
    same = DocumentChunk.language == language
    found = _nearest(db, vector, scope, same, SAME_LANGUAGE)
    found += _nearest(db, vector, scope, or_(~same, DocumentChunk.language.is_(None)), OTHER_LANGUAGE)
    missing = set(scope.document_ids) - {e.document_id for e in found if e.similarity >= scope.min_similarity}
    others = [e for d in missing for e in _nearest(db, vector, scope, DocumentChunk.document_id == d, 1)]
    found += sorted(others, key=lambda e: -e.similarity)[:OTHER_DOCUMENTS]
    if best := _with_the_words(db, vector, scope, question):
        found += _nearest(db, vector, scope, DocumentChunk.id.in_(best), EXACT_WORDS)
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


def _with_the_words(db: Session, vector: Sequence[float], scope: Scope, question: str) -> list[int]:
    """The passages that share the most words with the question. A rare word counts more than a common one."""
    found = dict.fromkeys(w for w in re.findall(r"\w+", question.lower()) if len(w) > 2 or w.isdigit())
    words = list(found)[:_MOST_WORDS]
    if len(words) < 2:
        return []
    distance = DocumentChunk.embedding.cosine_distance(vector)
    has = [DocumentChunk.text.regexp_match(rf"\m{word}", flags="i") for word in words]  # \m is the start of a word
    rows = db.execute(select(DocumentChunk.id, distance, *has).join(Document).where(*_allowed(scope))).all()
    counts = [sum(row[n] for row in rows) for n in range(2, len(words) + 2)]
    weights = [math.log(len(rows) / count) if count else 0 for count in counts]
    scored = [(sum(w for w, hit in zip(weights, row[2:], strict=True) if hit), row) for row in rows if sum(row[2:]) > 1]
    scored.sort(key=lambda item: (-item[0], item[1][1], item[1][0]))
    return [row[0] for score, row in scored[:EXACT_WORDS] if score > 0]


def _allowed(scope: Scope) -> tuple:
    """Every search uses these conditions, so none can reach a document that the reader may not see."""
    return (
        Document.status == DocumentStatus.SEARCHABLE,
        Document.approved_at.is_not(None),
        Document.superseded_at.is_(None),
        Document.id.in_(scope.document_ids),
        DocumentChunk.index_id == scope.index_id,  # vectors from different models are not comparable
    )


def _nearest(db: Session, vector: Sequence[float], scope: Scope, condition, limit: int) -> list[Evidence]:
    distance = DocumentChunk.embedding.cosine_distance(vector)
    rows = db.execute(
        select(DocumentChunk, Document.name, distance)
        .join(Document)
        .where(*_allowed(scope), condition)
        .order_by(distance, DocumentChunk.id)
        .limit(limit)
    )
    return [
        Evidence(c.id, c.document_id, name, c.pdf_page, c.printed_page, c.text, round(1 - d, 4)) for c, name, d in rows
    ]
