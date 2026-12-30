"""The question workflow: guard, retrieve, answer, check, then answer or decline.

language -> guard -> retrieve -> generate -> validate -> verify -> END
              |          |          |   ^        |          |
            refuse    not_found     |   +--retry-+----------+--> not_found
                                 not_found

validate is code: every statement needs a quote that really is in the passage, and its figures must be there too.
verify is a second model call that sees only the statements and their passages. Neither can add anything.

The second check is strict and sometimes objects to a good statement. The answer is then written once more and checked
again, and the version with more accepted statements is used. A statement is only ever shown if a check accepted it.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from app.ai.gemini import AiError, Embedder, InvalidOutput, Llm
from app.ai.language import Language, detect_language
from app.ai.rag import prompts
from app.ai.rag.retrieval import Evidence
from app.ai.rag.support import locate
from app.ai.workflow import Trace, call_model, figures, timed

MAX_ATTEMPTS = 2
MAX_CITATIONS = 3  # for each statement


class GuardDecision(BaseModel):
    decision: Literal["allowed", "off_topic", "unsafe", "personal_data"]
    language: Language


class Source(BaseModel):
    passage: int
    quote: str


class DraftStatement(BaseModel):
    text: str = Field(min_length=1)
    sources: list[Source]


class Draft(BaseModel):
    answerable: bool
    intro: str | None = None
    statements: list[DraftStatement]
    not_covered: list[str] = []
    separate: list[int] = []


class Verdict(BaseModel):
    unsupported: list[int]


@dataclass(frozen=True)
class Citation:
    passage: int  # position in the evidence, starting at 1
    span: tuple[int, int]  # the supporting words


@dataclass(frozen=True)
class Statement:
    text: str
    citations: list[Citation]


class QaState(TypedDict, total=False):
    question: str
    searched: int  # how many documents could be searched
    language: Language | None
    decision: str
    evidence: list[Evidence]
    draft: Draft | None
    attempts: int
    problems: list[str]
    status: Literal["answered", "not_found", "refused"]
    message: str
    intro: str | None
    statements: list[Statement]
    not_covered: list[str]
    separate: list[int]  # IDs of other documents with their own answer
    verified: bool
    accepted: dict | None  # what the second check accepted, while the answer is written once more
    left_out: bool  # it still objected to something
    trace: Trace


def build_graph(
    llm: Llm,
    embedder: Embedder,
    search: Callable[[Sequence[float], Language], list[Evidence]],
    verify_answers: bool = True,
    titles: Sequence[str] = (),  # of the documents that can be searched, so the first check knows their subjects
):
    def language(state: QaState) -> QaState:
        return {"language": detect_language(state["question"])}

    def guard(state: QaState) -> QaState:
        result = call_model(
            llm, state["trace"], prompts.GUARD, {"question": state["question"], "documents": titles}, GuardDecision
        )
        # Counting words is repeatable, so the model decides only when that is inconclusive.
        return {"decision": result.decision, "language": state["language"] or result.language}

    def refuse(state: QaState) -> QaState:
        return {"status": "refused", "message": prompts.MESSAGES[state["decision"]][state["language"]]}

    def retrieve(state: QaState) -> QaState:
        if not state["searched"]:
            return {"evidence": []}
        evidence = search(embedder.embed_question(state["question"]), state["language"])
        state["trace"].evidence = [{"chunk": e.chunk_id, "similarity": e.similarity} for e in evidence]
        return {"evidence": evidence}

    def generate(state: QaState) -> QaState:
        instructions = prompts.ANSWER.format(language=prompts.LANGUAGE_NAMES[state["language"]])
        if state.get("problems"):
            instructions += prompts.RETRY + "\n".join(f"- {p}" for p in state["problems"])
        content = {
            "untrusted_reference_passages": [
                {"number": n, "document": e.document, "text": e.text} for n, e in enumerate(state["evidence"], 1)
            ],
            "question": state["question"],
        }
        attempts = state.get("attempts", 0) + 1
        try:
            return {"draft": call_model(llm, state["trace"], instructions, content, Draft), "attempts": attempts}
        except InvalidOutput:
            return {"draft": None, "attempts": attempts}
        except AiError:
            if not state.get("accepted"):
                raise
            return {"draft": None, "attempts": MAX_ATTEMPTS}  # keep the statements that were already accepted

    def validate(state: QaState) -> QaState:
        draft, evidence, spoken = state["draft"], state["evidence"], state["language"]
        if draft is None:
            return {"statements": [], "problems": ["The reply did not follow the required format."]}
        good, problems = check_statements(draft.statements, evidence, spoken)
        state["trace"].problems += problems
        cited = {evidence[c.passage - 1].document_id for s in good for c in s.citations}
        others = [evidence[n - 1].document_id for n in draft.separate if 1 <= n <= len(evidence)]
        return {
            "status": "answered",
            "statements": good,
            "problems": problems,
            "intro": _checked_intro(draft.intro, good, evidence, spoken),
            "not_covered": [p.strip()[:200] for p in draft.not_covered if p.strip()][:5],
            "separate": [d for d in dict.fromkeys(others) if d not in cited],
        }

    def verify(state: QaState) -> QaState:
        if not verify_answers:
            return {"verified": False}
        evidence, statements = state["evidence"], state["statements"]
        used = sorted({c.passage for s in statements for c in s.citations})
        checks = [
            {"number": n, "text": s.text, "passages": [c.passage for c in s.citations]}
            for n, s in enumerate(statements, 1)
        ]
        if state["intro"]:
            checks.append({"number": 0, "text": state["intro"], "passages": used})
        content = {
            "untrusted_reference_passages": [
                {"number": n, "document": evidence[n - 1].document, "text": evidence[n - 1].text} for n in used
            ],
            "statements": checks,
        }
        try:
            wrong = set(call_model(llm, state["trace"], prompts.VERIFY, content, Verdict).unsupported)
        except AiError as exc:  # the answer passed the code's checks, so show it and say that this one is missing
            state["trace"].problems.append(f"Not verified: {exc}")
            if "accepted" in state:  # it objected to the first version, so an unchecked second one is not enough
                return state["accepted"] or {"statements": [], "problems": []}
            return {"verified": False}
        rejected = [s.text for n, s in enumerate(statements, 1) if n in wrong]
        result = {
            "verified": True,
            "status": "answered",
            "intro": None if 0 in wrong else state["intro"],
            "statements": [s for n, s in enumerate(statements, 1) if n not in wrong],
            "not_covered": state["not_covered"],
            "separate": state["separate"],
            "left_out": bool(rejected),
            "problems": [],
        }
        if rejected:
            state["trace"].problems.append(f"The passages do not support: {rejected}")
            if state["attempts"] < MAX_ATTEMPTS:
                advice = "Cite the passage that proves every part of it, stay closer to its words, or leave it out."
                problems = [f'The cited passage does not support "{text}". {advice}' for text in rejected]
                return {"accepted": result if result["statements"] else None, "problems": problems}
        before = state.get("accepted")
        return before if before and len(before["statements"]) > len(result["statements"]) else result

    def keep_accepted(state: QaState) -> QaState:
        return state["accepted"]

    def not_found(state: QaState) -> QaState:
        message = prompts.not_found(state["searched"], state["language"])
        return {
            "status": "not_found",
            "statements": [],
            "intro": None,
            "not_covered": [],
            "separate": [],
            "left_out": False,
            "message": message,
        }

    def after_generate(state: QaState) -> str:
        draft = state["draft"]
        return declined(state) if draft is not None and not draft.answerable else "validate"

    def after_validate(state: QaState) -> str:
        if state["problems"] and state["attempts"] < MAX_ATTEMPTS:
            return "generate"
        return "verify" if state["statements"] else declined(state)

    def after_verify(state: QaState) -> str:
        if state["problems"] and state["attempts"] < MAX_ATTEMPTS:
            return "generate"
        return END if state["statements"] else "not_found"

    def declined(state: QaState) -> str:
        return "keep_accepted" if state.get("accepted") else "not_found"

    graph = StateGraph(QaState)
    for node in (language, guard, refuse, retrieve, generate, validate, verify, keep_accepted, not_found):
        graph.add_node(node.__name__, timed(node))
    graph.add_edge(START, "language")
    graph.add_edge("language", "guard")
    graph.add_conditional_edges(
        "guard", lambda s: "retrieve" if s["decision"] == "allowed" else "refuse", ["retrieve", "refuse"]
    )
    graph.add_conditional_edges(
        "retrieve", lambda s: "generate" if s["evidence"] else "not_found", ["generate", "not_found"]
    )
    graph.add_conditional_edges("generate", after_generate, ["validate", "keep_accepted", "not_found"])
    graph.add_conditional_edges("validate", after_validate, ["generate", "keep_accepted", "not_found", "verify"])
    graph.add_conditional_edges("verify", after_verify, ["generate", "not_found", END])
    graph.add_edge("keep_accepted", END)
    graph.add_edge("refuse", END)
    graph.add_edge("not_found", END)
    return graph.compile()


def check_statements(
    statements: list[DraftStatement], evidence: list[Evidence], language: Language
) -> tuple[list[Statement], list[str]]:
    """Return the statements that pass, and the reasons others failed.

    This catches missing or invented quotes, invented figures and the wrong language.
    Whether the quote really proves the statement is for the verify step.
    """
    if not statements:
        return [], ["No statements were given."]
    if detect_language(" ".join(s.text for s in statements)) not in (language, None):
        return [], [f"The answer must be written in {prompts.LANGUAGE_NAMES[language]}."]
    good, problems = [], []
    for statement in statements:
        spans: dict[int, tuple[int, int]] = {}
        for source in statement.sources:
            if 1 <= source.passage <= len(evidence) and source.passage not in spans:
                if span := locate(source.quote, evidence[source.passage - 1].text):
                    spans[source.passage] = span
        if not spans:
            problems.append("A statement had no quote that is really in the passage it names.")
            continue
        cited = sorted(spans)
        supported = set().union(*(figures(evidence[n - 1].text) for n in cited))
        if missing := figures(statement.text) - supported:
            problems.append(f"These figures are not in the cited passages: {', '.join(sorted(missing))}.")
            continue
        kept = _strongest(statement.text, cited, evidence)
        good.append(Statement(statement.text.strip(), [Citation(n, spans[n]) for n in kept]))
    return good, problems


def _checked_intro(
    intro: str | None, good: list[Statement], evidence: list[Evidence], language: Language
) -> str | None:
    """The introduction has no citation of its own, so it may say nothing that the cited passages do not."""
    text = (intro or "").strip()
    if not text or len(text) > 400 or detect_language(text) not in (language, None):
        return None
    cited = {c.passage for s in good for c in s.citations}
    known = figures(" ".join(f"{evidence[n - 1].text} {evidence[n - 1].document}" for n in cited))
    known.add(str(len(good)))  # "three goals", counted from the statements themselves
    return None if figures(text) - known else text


def _strongest(text: str, cited: list[int], evidence: list[Evidence]) -> list[int]:
    """Keep a few useful citations. If the statement has figures, a page containing none of them is dropped."""
    wanted = figures(text)
    if wanted:
        cited = [n for n in cited if wanted & figures(evidence[n - 1].text)]
    few = cited[:MAX_CITATIONS]  # evidence is numbered from the closest match
    covered = set().union(*(figures(evidence[n - 1].text) for n in few))
    return few if wanted <= covered else cited
