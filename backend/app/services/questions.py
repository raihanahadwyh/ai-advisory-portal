"""Answers one question and records the outcome."""

from sqlalchemy.orm import Session

from app.ai.gemini import AiError, Embedder, Llm
from app.ai.ingestion import injection
from app.ai.language import detect_language
from app.ai.rag import prompts
from app.ai.rag.graph import QaState, build_graph
from app.ai.rag.retrieval import Evidence, Scope, drop_orders, search
from app.ai.workflow import Trace
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.privacy import mask_identifiers
from app.database.models import Document, User
from app.schemas.api import AnswerOut, CitationOut, DocumentRef, PassageOut, StatementOut
from app.services import saved
from app.services.documents import readable_documents
from app.services.query_log import check_rate, logged_request

MOST_OTHERS = 2  # the page compares at most three documents
TRANSLATION_PAGES = 20  # below this, two documents often have the same number of pages by chance


def run_workflow(
    db: Session, llm: Llm, embedder: Embedder, question: str, trace: Trace, documents: list[Document]
) -> QaState:
    settings = get_settings()
    # Decided before any search, so a passage from a document that is not open never reaches the model.
    scope = Scope(tuple(d.id for d in documents), settings.index_id, settings.min_similarity)

    def find(vector, language) -> list[Evidence]:
        evidence, dropped = drop_orders(db, search(db, vector, language, scope, question))
        if dropped:
            trace.notes.append(f"Passages held back because they give orders to an AI: {dropped}")
        return evidence

    titles = [d.name[:150] for d in documents[:60] if not injection.find(d.name)]
    graph = build_graph(llm, embedder, find, settings.verify_answers, titles)
    return graph.invoke({"question": question, "searched": len(documents), "trace": trace})


def ask(
    db: Session, llm: Llm, embedder: Embedder, user: User, question: str, document_ids: list[int] | None = None
) -> AnswerOut:
    documents = readable_documents(db)
    if document_ids:
        # Unknown and unavailable documents are treated alike, so the reply says nothing about them.
        documents = [d for d in documents if d.id in document_ids]
        if not documents:
            raise AppError(404, "no_such_document", "The chosen documents are not available.")
    check_rate(user)
    question = mask_identifiers(question.strip())
    trace = Trace()
    versions = {
        "prompt_version": prompts.VERSION, "embedding_model": embedder.name, "documents": [d.id for d in documents],
    }  # fmt: skip
    with logged_request(db, "question", user, question, llm.name, trace, versions) as entry:
        source = {}
        try:
            answer = to_answer(run_workflow(db, llm, embedder, question, trace, documents), documents)
            entry.model = llm.name  # it may have been the backup
            if answer.status == "answered":
                source = {"reply": answer.model_dump(mode="json")}  # for app/services/saved.py
        except AiError as exc:
            if (answer := saved.answer(db, question, documents)) is None:
                raise
            trace.problems.append(f"An earlier answer was shown: {exc}")
            entry.model, source = None, {"saved_from": answer.saved_at.isoformat()}
        entry.details = source
        entry.status, entry.language = answer.status, answer.language
        lines = [answer.message or "", answer.intro or "", *(s.text for s in answer.statements)]
        lines += [f"[not found: {part}]" for part in answer.not_covered]
        entry.answer = "\n".join(line for line in lines if line)
        entry.sources = [
            c.model_dump(include={"number", "document", "version", "pdf_page", "printed_page"})
            for c in answer.citations
        ]
    answer.reference = entry.reference
    return answer


def reference(document: Document) -> DocumentRef:
    return DocumentRef(id=document.id, name=document.name, issuer=document.issuer, version=document.version)


def is_translation(first: Document, second: Document, evidence: list[Evidence]) -> bool:
    """Whether two documents look like one publication in two languages: as many pages, in different languages.

    The model is told that a translation is not a different answer, but it often reports one.
    """
    if first.page_count != second.page_count or first.page_count < TRANSLATION_PAGES:
        return False
    spoken = [detect_language(" ".join(e.text for e in evidence if e.document_id == d.id)) for d in (first, second)]
    return None not in spoken and spoken[0] != spoken[1]


def other_answers(others: list[Document], cited: list[Document], evidence: list[Evidence]) -> list[Document]:
    """The documents that may answer differently, as the model reported them, without the reports known to be wrong.

    The model sometimes names every document it was given, also those that do not answer the question at all.
    """
    if len(others) > MOST_OTHERS:
        return []
    return [d for d in others if not any(is_translation(d, c, evidence) for c in cited)]


def to_answer(state: QaState, documents: list[Document]) -> AnswerOut:
    """Number the cited pages in reading order. Pages come from the database, never from the model."""
    by_id = {d.id: d for d in documents}
    numbers: dict[tuple[int, int], int] = {}
    citations: list[CitationOut] = []

    def cite(evidence: Evidence, span: tuple[int, int]) -> int:
        key = (evidence.document_id, evidence.pdf_page)
        if key not in numbers:
            numbers[key] = len(numbers) + 1
            source = reference(by_id[evidence.document_id])
            citations.append(
                CitationOut(
                    number=numbers[key],
                    document_id=source.id,
                    document=source.name,
                    issuer=source.issuer,
                    version=source.version,
                    pdf_page=evidence.pdf_page,
                    printed_page=evidence.printed_page,
                    passages=[],
                )
            )
        passages = citations[numbers[key] - 1].passages
        passage = next((p for p in passages if p.text == evidence.text), None)
        if passage is None:
            passage = PassageOut(text=evidence.text, highlights=[])
            passages.append(passage)
        passage.highlights = _merge([*passage.highlights, span])
        return numbers[key]

    statements = [
        StatementOut(
            text=s.text,
            citations=list(dict.fromkeys(cite(state["evidence"][c.passage - 1], c.span) for c in s.citations)),
        )
        for s in state.get("statements", [])
    ]
    cited = [by_id[i] for i in dict.fromkeys(c.document_id for c in citations)]
    others = [by_id[i] for i in state.get("separate", []) if statements]
    separate = other_answers(others, cited, state.get("evidence", []))
    return AnswerOut(
        status=state["status"],
        language=state["language"],
        message=state.get("message"),
        intro=state.get("intro"),
        statements=statements,
        citations=citations,
        not_covered=state.get("not_covered", []) if statements else [],
        searched=[reference(d) for d in documents] if state["status"] != "refused" else [],
        separate=[reference(d) for d in separate],
        verified=state.get("verified", False),
        left_out=state.get("left_out", False),
    )


def _merge(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    merged: list[tuple[int, int]] = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged
