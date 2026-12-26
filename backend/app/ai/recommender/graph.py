"""The recommendation workflow.

language -> understand -> rank -> explain -> END
                |           |
                |        no_match
                +-> refuse, clarify (once) or no_match
"""

from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ConfigDict

from app.ai.gemini import AiError, Llm
from app.ai.language import Language, detect_language
from app.ai.recommender import texts
from app.ai.recommender.catalogue import NeedTag, Product
from app.ai.recommender.ranking import Match, Needs, rank
from app.ai.workflow import Trace, call_model, figures, timed


class Understanding(Needs):
    """The model's whole reply. It has no field for a product, so it cannot choose one."""

    # Make the model fill in every field, even with null, so nothing is skipped by accident.
    model_config = ConfigDict(json_schema_extra=lambda schema: schema.update(required=list(schema["properties"])))

    decision: Literal["in_scope", "off_topic", "unsafe", "personal_data"]
    language: Language
    not_covered: bool = False
    question: str | None = None


class Reason(BaseModel):
    product_id: str
    text: str


class Reasons(BaseModel):
    reasons: list[Reason]


class RecommendState(TypedDict, total=False):
    request: str
    already_asked: bool
    language: Language | None
    understanding: Understanding
    matches: list[Match]
    reasons: dict[str, str]
    status: Literal["recommended", "clarifying", "no_match", "refused"]
    message: str | None
    trace: Trace


def build_graph(llm: Llm, products: list[Product]):
    def language(state: RecommendState) -> RecommendState:
        return {"language": detect_language(state["request"])}

    def understand(state: RecommendState) -> RecommendState:
        known = state["language"]
        instructions = texts.UNDERSTAND.format(
            tags="\n".join(f"- {tag}: {names['en']}" for tag, names in texts.TAG_NAMES.items()),
            language={"ms": "Bahasa Melayu", "en": "English", None: "the language of the request"}[known],
        )
        if state["already_asked"]:
            instructions += texts.SECOND_TRY
        result = call_model(llm, state["trace"], instructions, {"request": state["request"]}, Understanding)
        result.tags = list(dict.fromkeys(result.tags))
        if result.setting and not texts.mentions_setting(state["request"], result.setting):
            state["trace"].notes.append(f"Ignored a guessed setting: {result.setting}")
            result.setting = None
        return {"understanding": result, "language": known or result.language}

    def refuse(state: RecommendState) -> RecommendState:
        return {"status": "refused", "message": texts.MESSAGES[state["understanding"].decision][state["language"]]}

    def clarify(state: RecommendState) -> RecommendState:
        question, spoken = (state["understanding"].question or "").strip(), state["language"]
        usable = 10 <= len(question) <= 300 and detect_language(question) in (spoken, None)
        return {"status": "clarifying", "message": question if usable else texts.MESSAGES["clarify"][spoken]}

    def no_match(state: RecommendState) -> RecommendState:
        areas = texts.tag_list(list(NeedTag), state["language"])
        return {"status": "no_match", "message": texts.MESSAGES["no_match"][state["language"]].format(areas=areas)}

    def rank_products(state: RecommendState) -> RecommendState:
        matches = rank(products, state["understanding"])
        notes = []
        if matches and not matches[0].exact:
            notes.append(texts.MESSAGES["no_exact"][state["language"]])
        if 0 < len(matches) < 3:
            notes.append(texts.MESSAGES["fewer"][state["language"]])
        return {"matches": matches, "status": "recommended", "message": " ".join(notes) or None}

    def explain(state: RecommendState) -> RecommendState:
        needs, spoken, matches = state["understanding"], state["language"], state["matches"]
        content = {
            "request": state["request"],
            "products": [
                {
                    "product_id": m.product.id,
                    "match": "exact" if m.exact else "partial",
                    "facts": texts.facts(m.product, spoken),
                    "shortfalls_listed_by_the_portal": [texts.shortfall(r, m, needs, spoken) for r in m.unmet],
                }
                for m in matches
            ],
        }
        instructions = texts.EXPLAIN.format(language={"ms": "Bahasa Melayu", "en": "English"}[spoken])
        try:
            reply = call_model(llm, state["trace"], instructions, content, Reasons)
            written = {r.product_id: r.text.strip() for r in reply.reasons}
        except AiError as exc:  # the ranking is still valid, so show it with plain wording
            state["trace"].problems.append(f"Reasons not written: {exc}")
            written = {}
        reasons = {}
        for m in matches:
            text = written.get(m.product.id, "")
            if problem := check_reason(text, m, needs, spoken, state["request"]):
                state["trace"].problems.append(f"{m.product.id}: {problem}")
                text = texts.fallback_reason(m, needs, spoken)
            reasons[m.product.id] = text
        return {"reasons": reasons}

    def after_understand(state: RecommendState) -> str:
        found = state["understanding"]
        if found.decision != "in_scope":
            return "refuse"
        if found.tags:
            return "rank_products"
        return "no_match" if found.not_covered or state["already_asked"] else "clarify"

    graph = StateGraph(RecommendState)
    for node in (language, understand, refuse, clarify, no_match, rank_products, explain):
        graph.add_node(node.__name__, timed(node))
    graph.add_edge(START, "language")
    graph.add_edge("language", "understand")
    graph.add_conditional_edges("understand", after_understand, ["refuse", "clarify", "no_match", "rank_products"])
    graph.add_conditional_edges(
        "rank_products", lambda s: "explain" if s["matches"] else "no_match", ["explain", "no_match"]
    )
    for last in ("refuse", "clarify", "no_match", "explain"):
        graph.add_edge(last, END)
    return graph.compile()


def check_reason(text: str, match: Match, needs: Needs, language: Language, request: str) -> str | None:
    """Return why a reason must not be shown, or None. Unmet requirements are listed by code either way."""
    if not 10 <= len(text) <= 600:
        return "missing or wrong length"
    if detect_language(text) not in (language, None):
        return "wrong language"
    lacks = " ".join(texts.shortfall(r, match, needs, language) for r in match.unmet)
    allowed = figures(" ".join(texts.facts(match.product, language).values()) + " " + lacks + " " + request)
    if invented := figures(text) - allowed:
        return f"figures not in the catalogue: {', '.join(sorted(invented))}"
    return None
