"""Answers one question and records the outcome."""

from sqlalchemy.orm import Session

from app.ai.gemini import Embedder, Llm
from app.ai.rag import prompts
from app.ai.rag.graph import QaState, build_graph
from app.ai.rag.retrieval import Evidence, search
from app.ai.workflow import Trace
from app.core.config import get_settings
from app.core.privacy import mask_identifiers
from app.database.models import User
from app.schemas.api import AnswerOut, CitationOut, StatementOut
from app.services.query_log import check_rate, logged_request


def run_workflow(db: Session, llm: Llm, embedder: Embedder, question: str, trace: Trace) -> QaState:
    settings = get_settings()
    floor = settings.min_similarity
    graph = build_graph(llm, embedder, lambda vector, language: search(db, vector, settings.index_id, language, floor))
    return graph.invoke({"question": question, "trace": trace})


def ask(db: Session, llm: Llm, embedder: Embedder, user: User, question: str) -> AnswerOut:
    check_rate(user)
    question = mask_identifiers(question.strip())
    trace = Trace()
    versions = {"prompt_version": prompts.VERSION, "embedding_model": embedder.name}
    with logged_request(db, "question", user, question, llm.name, trace, versions) as entry:
        answer = to_answer(run_workflow(db, llm, embedder, question, trace))
        entry.status, entry.language = answer.status, answer.language
        entry.answer = answer.message or "\n".join(s.text for s in answer.statements)
        entry.sources = [c.model_dump(exclude={"excerpt"}) for c in answer.citations]
        return answer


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
