"""The question workflow: detect language, guard, retrieve, answer, validate, then answer or decline.

language -> guard -> retrieve -> generate -> validate -> END
              |          |          |   ^        |
            refuse    not_found     |   +--retry-+
                                 not_found
"""

import json
import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from app.ai.gemini import Embedder, InvalidOutput, Llm
from app.ai.language import Language, detect_language
from app.ai.rag import prompts
from app.ai.rag.retrieval import Evidence

MAX_ATTEMPTS = 2


class GuardDecision(BaseModel):
    decision: Literal["allowed", "off_topic", "unsafe", "personal_data"]
    language: Language


class DraftStatement(BaseModel):
    text: str = Field(min_length=1)
    evidence: list[int]


class Draft(BaseModel):
    answerable: bool
    statements: list[DraftStatement]


@dataclass
class Trace:
    """What happened, for the log. Holds no document text."""

    stages: list[dict] = field(default_factory=list)
    evidence: list[dict] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0


class QaState(TypedDict, total=False):
    question: str
    language: Language | None
    decision: str
    evidence: list[Evidence]
    draft: Draft | None
    attempts: int
    problems: list[str]
    status: Literal["answered", "not_found", "refused"]
    message: str
    statements: list[DraftStatement]
    trace: Trace


def build_graph(llm: Llm, embedder: Embedder, search: Callable[[Sequence[float], Language], list[Evidence]]):
    def call_model(state: QaState, instructions: str, content: dict, schema):
        value, usage = llm.generate(instructions, json.dumps(content, ensure_ascii=False), schema)
        state["trace"].input_tokens += usage.input_tokens
        state["trace"].output_tokens += usage.output_tokens
        return value

    def language(state: QaState) -> QaState:
        return {"language": detect_language(state["question"])}

    def guard(state: QaState) -> QaState:
        result = call_model(state, prompts.GUARD, {"question": state["question"]}, GuardDecision)
        # Counting words is repeatable, so the model decides only when that is inconclusive.
        return {"decision": result.decision, "language": state["language"] or result.language}

    def refuse(state: QaState) -> QaState:
        return {"status": "refused", "message": prompts.MESSAGES[state["decision"]][state["language"]]}

    def retrieve(state: QaState) -> QaState:
        evidence = search(embedder.embed_question(state["question"]), state["language"])
        state["trace"].evidence = [{"chunk": e.chunk_id, "similarity": e.similarity} for e in evidence]
        return {"evidence": evidence}

    def generate(state: QaState) -> QaState:
        instructions = prompts.ANSWER.format(language=prompts.LANGUAGE_NAMES[state["language"]])
        if state.get("problems"):
            instructions += prompts.RETRY + "\n".join(f"- {p}" for p in state["problems"])
        content = {
            "evidence": [
                {"number": n, "document": e.document, "text": e.text} for n, e in enumerate(state["evidence"], 1)
            ],
            "question": state["question"],
        }
        attempts = state.get("attempts", 0) + 1
        try:
            return {"draft": call_model(state, instructions, content, Draft), "attempts": attempts}
        except InvalidOutput:
            return {"draft": None, "attempts": attempts}

    def validate(state: QaState) -> QaState:
        if state["draft"] is None:
            good, problems = [], ["The reply did not follow the required format."]
        else:
            good, problems = check_statements(state["draft"].statements, state["evidence"], state["language"])
        state["trace"].problems += problems
        return {"statements": good, "problems": problems, "status": "answered"}

    def not_found(state: QaState) -> QaState:
        return {"status": "not_found", "statements": [], "message": prompts.MESSAGES["not_found"][state["language"]]}

    def after_generate(state: QaState) -> str:
        draft = state["draft"]
        return "not_found" if draft is not None and not draft.answerable else "validate"

    def after_validate(state: QaState) -> str:
        if state["problems"] and state["attempts"] < MAX_ATTEMPTS:
            return "generate"
        return END if state["statements"] else "not_found"

    graph = StateGraph(QaState)
    for node in (language, guard, refuse, retrieve, generate, validate, not_found):
        graph.add_node(node.__name__, _timed(node))
    graph.add_edge(START, "language")
    graph.add_edge("language", "guard")
    graph.add_conditional_edges(
        "guard", lambda s: "retrieve" if s["decision"] == "allowed" else "refuse", ["retrieve", "refuse"]
    )
    graph.add_conditional_edges(
        "retrieve", lambda s: "generate" if s["evidence"] else "not_found", ["generate", "not_found"]
    )
    graph.add_conditional_edges("generate", after_generate, ["validate", "not_found"])
    graph.add_conditional_edges("validate", after_validate, ["generate", "not_found", END])
    graph.add_edge("refuse", END)
    graph.add_edge("not_found", END)
    return graph.compile()


def _timed(node: Callable[[QaState], QaState]) -> Callable[[QaState], QaState]:
    def run(state: QaState) -> QaState:
        stage = {"stage": node.__name__, "ok": False}
        state["trace"].stages.append(stage)
        started = time.perf_counter()
        try:
            result = node(state)
            stage["ok"] = True
            return result
        finally:
            stage["ms"] = round((time.perf_counter() - started) * 1000)

    return run


def check_statements(
    statements: list[DraftStatement], evidence: list[Evidence], language: Language
) -> tuple[list[DraftStatement], list[str]]:
    """Return the statements that pass, and the reasons others failed.

    This catches missing evidence, invented figures and the wrong language. It
    cannot prove that a paraphrase is faithful; the evaluation set covers that.
    """
    if not statements:
        return [], ["No statements were given."]
    if detect_language(" ".join(s.text for s in statements)) not in (language, None):
        return [], [f"The answer must be written in {prompts.LANGUAGE_NAMES[language]}."]
    good, problems = [], []
    for statement in statements:
        cited = sorted({n for n in statement.evidence if 1 <= n <= len(evidence)})
        if not cited:
            problems.append("A statement had no valid evidence number.")
            continue
        supported = set().union(*(_figures(evidence[n - 1].text) for n in cited))
        if missing := _figures(statement.text) - supported:
            problems.append(f"These figures are not in the cited evidence: {', '.join(sorted(missing))}.")
            continue
        good.append(DraftStatement(text=statement.text.strip(), evidence=cited))
    return good, problems


def _figures(text: str) -> set[str]:
    return {match.replace(",", "") for match in re.findall(r"\d+(?:[.,]\d+)*", text)}
