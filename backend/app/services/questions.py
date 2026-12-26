"""Answers one question and records the outcome."""

import logging
import time
from dataclasses import asdict

from sqlalchemy.orm import Session

from app.ai.gemini import AiError, Embedder, Llm
from app.ai.rag import prompts
from app.ai.rag.graph import QaState, Trace, build_graph
from app.ai.rag.retrieval import Evidence, search
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.logging import request_id_var
from app.core.privacy import mask_identifiers
from app.core.security import AttemptLimiter
from app.database.models import QueryLog, User
from app.schemas.api import AnswerOut, CitationOut, StatementOut

log = logging.getLogger("app.questions")
ai_requests = AttemptLimiter(limit=get_settings().ai_requests_per_minute, window_seconds=60)


def run_workflow(db: Session, llm: Llm, embedder: Embedder, question: str, trace: Trace) -> QaState:
    settings = get_settings()
    floor = settings.min_similarity
    graph = build_graph(llm, embedder, lambda vector, language: search(db, vector, settings.index_id, language, floor))
    return graph.invoke({"question": question, "trace": trace})


def ask(db: Session, llm: Llm, embedder: Embedder, user: User, question: str) -> AnswerOut:
    if ai_requests.is_blocked(str(user.id)):
        raise AppError(429, "too_many_requests", "You have asked many questions quickly. Wait a minute.")
    ai_requests.record(str(user.id))

    question = mask_identifiers(question.strip())
    trace, started = Trace(), time.perf_counter()
    entry = QueryLog(
        kind="question", user_id=user.id, request_id=request_id_var.get(), question=question,
        answer="", sources=[], status="error", model=llm.name, latency_ms=0, details={},
    )  # fmt: skip
    try:
        state = run_workflow(db, llm, embedder, question, trace)
        answer = to_answer(state)
        entry.status, entry.language = answer.status, answer.language
        entry.answer = answer.message or "\n".join(s.text for s in answer.statements)
        entry.sources = [c.model_dump(exclude={"excerpt"}) for c in answer.citations]
        return answer
    except AiError as exc:
        entry.answer = str(exc)
        raise AppError(503, "ai_unavailable", str(exc)) from exc
    finally:
        # Runs for every outcome, including unexpected errors.
        db.rollback()
        entry.latency_ms = round((time.perf_counter() - started) * 1000)
        entry.details = {
            **asdict(trace), "prompt_version": prompts.VERSION, "embedding_model": embedder.name,
        }  # fmt: skip
        db.add(entry)
        db.commit()
        log.info("question handled", extra={"status": entry.status, "duration_ms": entry.latency_ms})


def to_answer(state: QaState) -> AnswerOut:
    """Number the cited pages in reading order. Pages come from the database, never from the model."""
    numbers: dict[tuple[int, int], int] = {}
    citations: list[CitationOut] = []

    def cite(evidence: Evidence) -> int:
        key = (evidence.document_id, evidence.pdf_page)
        if key not in numbers:
            numbers[key] = len(numbers) + 1
            citations.append(
                CitationOut(
                    number=numbers[key],
                    document=evidence.document,
                    pdf_page=evidence.pdf_page,
                    printed_page=evidence.printed_page,
                    excerpt=evidence.text,
                )
            )
        return numbers[key]

    statements = [
        StatementOut(text=s.text, citations=list(dict.fromkeys(cite(state["evidence"][n - 1]) for n in s.evidence)))
        for s in state.get("statements", [])
    ]
    return AnswerOut(
        status=state["status"], language=state["language"], message=state.get("message"),
        statements=statements, citations=citations,
    )  # fmt: skip
