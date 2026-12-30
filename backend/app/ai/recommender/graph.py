"""The recommendation workflow.

language -> understand -> rank -> explain -> END
                |
                +-> refuse, or clarify (once)

A need that the catalogue does not cover is ranked too, and gets the closest products.
When the user has already corrected the requirements, it starts at rank and calls no model.
"""

import re
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ConfigDict, create_model

from app.ai.gemini import AiError, Llm
from app.ai.language import Language, detect_language
from app.ai.recommender import texts
from app.ai.recommender.catalogue import Product
from app.ai.recommender.purposes import current
from app.ai.recommender.ranking import SOFTWARE, TOP, Conditions, Match, MatchClass, Needs, Requirement, Result, rank
from app.ai.workflow import Trace, call_model, figures, timed


class Understanding(Conditions):
    """The model's whole reply. It has no field for a product, so it cannot choose one."""

    # Make the model fill in every field, even with null, so nothing is skipped by accident.
    model_config = ConfigDict(json_schema_extra=lambda schema: schema.update(required=list(schema["properties"])))

    decision: Literal["in_scope", "off_topic", "unsafe", "personal_data"]
    language: Language
    not_covered: bool = False
    nearest: list[str] = []
    question: str | None = None


def _reply_schema() -> type[Understanding]:
    """The same reply, but only with the purposes of the catalogue in use."""
    keys = tuple(current().purposes)
    return create_model("Understanding", __base__=Understanding, tags=(list[Literal[keys]], []),
                        nearest=(list[Literal[keys]], []))  # fmt: skip


class Reason(BaseModel):
    product_id: str
    text: str


class Reasons(BaseModel):
    reasons: list[Reason]


Outcome = Literal["matched", "closest", "not_covered", "still_vague", "clarify", "off_topic", "unsafe", "personal_data"]


class RecommendState(TypedDict, total=False):
    request: str
    already_asked: bool
    language: Language | None
    understanding: Understanding
    needs: Needs
    basis: dict[Requirement, str]  # the user's words behind each assumption
    use_model: bool
    matches: list[Match]  # every product, best first
    shown: list[Match]
    reasons: dict[str, str]
    status: Literal["recommended", "clarifying", "no_match", "refused"]
    outcome: Outcome
    message: str | None
    trace: Trace


HEAVY, MEDICINE = "heavy_transport", "medicine_delivery"  # purposes of the supplied catalogue


def drop_lift_question(needs: Needs, products: list[Product]) -> None:
    """Software does not move, so floors say nothing about it."""
    suited = [p for p in products if set(p.primary_tags) & set(needs.tags)]
    if suited and Requirement.LIFT in needs.assumed and all(p.category == SOFTWARE for p in suited):
        needs.lift_required, needs.assumed = None, []


def interpret(
    found: Understanding, request: str, products: list[Product]
) -> tuple[Needs, dict[Requirement, str], list[str]]:
    """Keep only what the user's words support. A floor count suggests a lift, so it becomes an open question."""
    needs = Needs.model_validate(found.model_dump(include=set(Conditions.model_fields)))
    notes, basis = [], {}
    known = current().purposes
    needs.tags = [
        t for t in dict.fromkeys(needs.tags or (found.nearest[:2] if found.not_covered else [])) if t in known
    ]
    both = {HEAVY, MEDICINE} <= set(needs.tags)
    if both and not texts.mentions_medicine(request):  # "heavy medical supplies" is one need, not two
        notes.append("Ignored a guessed purpose: medicine_delivery")
        needs.tags.remove(MEDICINE)
    needs.any_purpose = needs.any_purpose and len(needs.tags) > 1
    if needs.setting and not texts.mentions_setting(request, needs.setting):
        notes.append(f"Ignored a guessed setting: {needs.setting}")
        needs.setting = None
    if not texts.mentions_number(request):
        for name in ("min_payload_kg", "min_runtime_hours", "max_budget_rm", "max_lead_time_weeks"):
            if getattr(needs, name):
                notes.append(f"Ignored a guessed number: {name}")
                setattr(needs, name, None)
    if texts.mentions_lift(request):
        needs.lift_required = needs.lift_required or None
    elif floors := texts.mentioned_floors(request):
        needs.lift_required, needs.assumed = True, [Requirement.LIFT]
        needs.preferences = [r for r in needs.preferences if r != Requirement.LIFT]
        basis[Requirement.LIFT] = floors
    elif needs.lift_required:
        notes.append("Ignored a guessed lift requirement")
        needs.lift_required = None
    drop_lift_question(needs, products)
    if not needs.assumed:
        basis = {}
    needs.unsupported = [p.strip()[:120] for p in needs.unsupported if p.strip()]
    needs.purpose = "not_covered" if found.not_covered else "known" if needs.tags else "unclear"
    return needs, basis, notes


def build_graph(llm: Llm | None, products: list[Product]):
    def language(state: RecommendState) -> RecommendState:
        return {"language": state.get("language") or detect_language(state["request"])}

    def understand(state: RecommendState) -> RecommendState:
        known = state["language"]
        instructions = texts.UNDERSTAND.format(
            tags="\n".join(f"- {tag}: {purpose.en}" for tag, purpose in current().purposes.items()),
            kinds=", ".join(dict.fromkeys(p.category for p in products)),
            nearest_example=", such as food_delivery for a machine that cooks"
            if "food_delivery" in current().purposes
            else "",
            language={"ms": "Bahasa Melayu", "en": "English", None: "the language of the request"}[known],
        )
        if state["already_asked"]:
            instructions += texts.SECOND_TRY
        result = call_model(llm, state["trace"], instructions, {"request": state["request"]}, _reply_schema())
        needs, basis, notes = interpret(result, state["request"], products)
        state["trace"].notes += notes
        return {"understanding": result, "needs": needs, "basis": basis, "language": known or result.language}

    def refuse(state: RecommendState) -> RecommendState:
        decision = state["understanding"].decision
        return {"status": "refused", "outcome": decision, "message": texts.MESSAGES[decision][state["language"]]}

    def clarify(state: RecommendState) -> RecommendState:
        question, spoken = (state["understanding"].question or "").strip(), state["language"]
        usable = 10 <= len(question) <= 300 and detect_language(question) in (spoken, None)
        message = question if usable else texts.MESSAGES["clarify"][spoken]
        return {"status": "clarifying", "outcome": "clarify", "message": message}

    def rank_products(state: RecommendState) -> RecommendState:
        needs, spoken = state["needs"], state["language"]
        served = {tag for product in products for tag in product.primary_tags}
        if needs.purpose == "known" and not served & set(needs.tags):
            needs = needs.model_copy(update={"purpose": "not_covered"})  # a new catalogue may not have this purpose
        matches = rank(products, needs)
        shown = matches[:TOP]
        if needs.purpose != "known":
            outcome = "not_covered" if needs.purpose == "not_covered" else "still_vague"
            status, message = "no_match", texts.MESSAGES[outcome][spoken]
        elif all(c.met for c in shown[0].mandatory):
            status, outcome, message = "recommended", "matched", None
        else:
            status, outcome, message = "recommended", "closest", texts.MESSAGES["closest"][spoken]
        return {
            "needs": needs, "matches": matches, "shown": shown, "status": status, "outcome": outcome,
            "message": message,
        }  # fmt: skip

    def explain(state: RecommendState) -> RecommendState:
        needs, spoken, shown = state["needs"], state["language"], state["shown"]
        written: dict[str, str] = {}
        if state.get("use_model", True):
            content = {
                "request": state["request"],
                "products": [
                    {
                        "product_id": m.product.id,
                        "match": m.match,
                        "facts": texts.facts(m.product, spoken),
                        "gaps_listed_by_the_portal": _gaps(m, needs, spoken),
                    }
                    for m in shown
                ],
            }
            instructions = texts.EXPLAIN.format(language={"ms": "Bahasa Melayu", "en": "English"}[spoken])
            try:
                reply = call_model(llm, state["trace"], instructions, content, Reasons)
                written = {r.product_id: r.text.strip() for r in reply.reasons}
            except AiError as exc:  # the ranking is still valid, so show it with plain wording
                state["trace"].problems.append(f"Reasons not written: {exc}")
        reasons = {}
        for m in shown:
            text = written.get(m.product.id, "")
            if problem := check_reason(text, m, needs, spoken, state["request"]):
                if state.get("use_model", True):
                    state["trace"].problems.append(f"{m.product.id}: {problem}")
                text = texts.fallback_reason(m, needs, spoken)
            reasons[m.product.id] = text
        return {"reasons": reasons}

    def after_understand(state: RecommendState) -> str:
        found = state["understanding"]
        if found.decision != "in_scope":
            return "refuse"
        vague = state["needs"].purpose == "unclear"
        return "clarify" if vague and not state["already_asked"] else "rank_products"

    graph = StateGraph(RecommendState)
    for node in (language, understand, refuse, clarify, rank_products, explain):
        graph.add_node(node.__name__, timed(node))
    graph.add_edge(START, "language")
    graph.add_conditional_edges(
        "language", lambda s: "rank_products" if s.get("needs") else "understand", ["understand", "rank_products"]
    )
    graph.add_conditional_edges("understand", after_understand, ["refuse", "clarify", "rank_products"])
    graph.add_edge("rank_products", "explain")
    for last in ("refuse", "clarify", "explain"):
        graph.add_edge(last, END)
    return graph.compile()


def _gaps(match: Match, needs: Needs, language: Language) -> list[str]:
    return [texts.gap(c, match.product, needs, language) for c in match.criteria if c.result != Result.MET]


# "Meets all your requirements", in either language. Only the code may say what was met.
_CLAIMS_ALL = re.compile(
    r"\b(?:meets?|satisf\w+|fulfil\w*)\b[^.]{0,20}\b(?:all|every)\b|\bmemenuhi (?:semua|setiap)\b", re.IGNORECASE
)


_CALLS_IT_A_MATCH = re.compile(r"\bmatch|\bpadanan|\bsepadan", re.IGNORECASE)


def check_reason(text: str, match: Match, needs: Needs, language: Language, request: str) -> str | None:
    """Return why a reason must not be shown, or None. Gaps are listed by code either way."""
    if not 10 <= len(text) <= 600:
        return "missing or wrong length"
    if detect_language(text) not in (language, None):
        return "wrong language"
    if _CLAIMS_ALL.search(text):
        return "claims that everything is met"
    if match.match == MatchClass.RELATED and _CALLS_IT_A_MATCH.search(text):
        return "calls a related option a match"
    allowed = " ".join([*texts.facts(match.product, language).values(), *_gaps(match, needs, language), request])
    if invented := figures(text) - figures(allowed):
        return f"figures not in the catalogue: {', '.join(sorted(invented))}"
    return None
