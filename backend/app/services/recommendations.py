"""Recommends catalogue products for one need and records the outcome."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.gemini import AiError, Llm
from app.ai.recommender import purposes, texts
from app.ai.recommender.catalogue import Product
from app.ai.recommender.graph import RecommendState, build_graph, drop_lift_question
from app.ai.recommender.ranking import Criterion, Match, Needs, Requirement, Result, check
from app.ai.workflow import Trace
from app.core.errors import AppError
from app.core.privacy import mask_identifiers
from app.database.models import ProductRecord, QueryLog, User
from app.schemas.api import (
    CriterionOut,
    ExplanationOut,
    ProductOut,
    QuickReplyOut,
    RecommendationOut,
    RequirementOut,
)
from app.services import saved
from app.services.catalogue import purposes_in_use
from app.services.query_log import check_rate, check_recalculation_rate, logged_request, own_entry


def all_products(db: Session) -> list[Product]:
    """The products in use. From here on, this request uses their purposes too."""
    purposes.use(purposes_in_use(db))
    return [Product.model_validate(r) for r in db.scalars(select(ProductRecord).order_by(ProductRecord.id))]


def _require_products(db: Session) -> list[Product]:
    products = all_products(db)
    if not products:
        raise AppError(503, "catalogue_unavailable", "The product catalogue is not available yet.")
    return products


def run_workflow(db: Session, llm: Llm, request: str, already_asked: bool, trace: Trace) -> RecommendState:
    graph = build_graph(llm, all_products(db))
    return graph.invoke({"request": request, "already_asked": already_asked, "trace": trace})


def recommend(
    db: Session, llm: Llm, user: User, need: str, clarification_of: str | None = None, category: str | None = None
) -> RecommendationOut:
    parent = own_entry(db, user, clarification_of) if clarification_of else None
    if parent is not None and parent.status != "clarifying":
        raise AppError(404, "not_found", "That request can no longer be continued. Please start again.")
    products = _require_products(db)
    replies = purposes.current().quick_replies()
    if category is not None and (parent is None or category not in replies):
        raise AppError(422, "invalid_request", "Choose one of the suggested replies.")
    check_rate(user)
    need = mask_identifiers(need.strip())
    request = f"{parent.question}\n{need}" if parent else need
    trace = Trace()
    if category is None:
        return _answer(db, llm, user, need, request, trace, parent, None)
    # A quick reply names known purposes, so nothing has to be interpreted again.
    needs = Needs.model_validate(parent.details["needs"])
    needs.tags = list(replies[category][1])
    needs.any_purpose, needs.purpose = len(needs.tags) > 1, "known"
    drop_lift_question(needs, products)
    preset = {"needs": needs, "language": parent.language, "basis": parent.details.get("basis", {})}
    return _answer(db, llm, user, need, request, trace, parent, preset)


def recalculate(db: Session, user: User, reference: str, needs: Needs) -> RecommendationOut:
    """Apply the user's corrections. Rules only: no AI call, so the result is immediate and repeatable."""
    _require_products(db)
    check_recalculation_rate(user)
    parent = own_entry(db, user, reference)
    if parent.kind != "recommendation" or "needs" not in parent.details:
        raise AppError(404, "not_found", "That request can no longer be continued. Please start again.")
    before = Needs.model_validate(parent.details["needs"])
    # A purpose that the user has just chosen is known. Otherwise the earlier reading still holds.
    needs.purpose = before.purpose if needs.tags == before.tags else "known"
    if needs.purpose == "known" and not needs.tags:
        raise AppError(422, "purpose_needed", "Choose at least one purpose.")
    # These are the user's own earlier words. New ones are not accepted, because nobody would have checked them.
    needs.unsupported = [p for p in needs.unsupported if p in before.unsupported]
    needs.tags = list(dict.fromkeys(needs.tags))
    if not set(needs.tags) <= set(purposes.current().purposes):
        raise AppError(422, "purpose_needed", "Choose at least one purpose.")
    needs.any_purpose = needs.any_purpose and len(needs.tags) > 1
    preset = {
        "needs": needs, "language": parent.language or "ms", "basis": parent.details.get("basis", {}),
        "use_model": False,
    }  # fmt: skip
    request = parent.details.get("request", parent.question)
    return _answer(db, None, user, request, request, Trace(), parent, preset)


def _answer(
    db: Session, llm: Llm | None, user: User, need: str, request: str, trace: Trace, parent: QueryLog | None,
    preset: dict | None,
) -> RecommendationOut:  # fmt: skip
    parent_id = parent.id if parent else None
    version = {"prompt_version": f"recommend-{texts.VERSION}"}
    with logged_request(db, "recommendation", user, need, llm.name if llm else None, trace, version) as entry:
        entry.parent_id = parent_id
        saved_at = None
        if preset is None:
            try:
                state = run_workflow(db, llm, request, parent is not None, trace)
            except AiError as exc:
                earlier = saved.understanding(db, need) if parent is None else None
                if earlier is None:
                    raise
                trace.problems.append(f"The request was read as before: {exc}")
                needs, basis, language, saved_at = earlier
                state = build_graph(None, all_products(db)).invoke(
                    {"request": request, "already_asked": True, "trace": trace, "needs": needs, "basis": basis,
                     "language": language, "use_model": False}
                )  # fmt: skip
        else:
            graph = build_graph(llm, all_products(db))
            state = graph.invoke({"request": request, "already_asked": True, "trace": trace, **preset})
        result = to_result(state, request)
        result.saved_at = saved_at
        if llm is not None:
            entry.model = None if saved_at else llm.name  # it may have been the backup
        entry.status, entry.language = result.status, result.language
        entry.answer = _summary(result)
        entry.sources = [{"product": p.id, "name": p.name, "match": p.match} for p in result.products]
        entry.details = {
            "request": request,
            "outcome": result.outcome,
            "needs": state["needs"].model_dump(mode="json"),
            "basis": {str(k): v for k, v in state.get("basis", {}).items()},
            "edited_by_user": preset is not None and llm is None,
            **({"saved_from": saved_at.isoformat()} if saved_at else {}),
            # Every shown class can be traced to these results.
            "checks": {
                m.product.id: {
                    "class": m.match,
                    "score": m.score,
                    "results": [
                        f"{c.requirement}{':' + '+'.join(c.tags) if c.tags else ''}={c.result}" for c in m.criteria
                    ],
                }
                for m in state.get("shown", [])
            },
        }
    result.reference = entry.reference
    return result


def to_result(state: RecommendState, request: str) -> RecommendationOut:
    language, needs, status = state["language"], state["needs"], state["status"]
    matches, shown = state.get("matches", []), state.get("shown", [])
    reviewed = status in ("recommended", "no_match")

    def product(match: Match) -> ProductOut:
        p, gap = match.product, texts.main_gap(match, needs, language)
        return ProductOut(
            id=p.id,
            name=p.name,
            category=p.category,
            match=match.match,
            count=texts.count(match, language),
            gap=texts.after_colon(gap) if gap else None,
            reason=state["reasons"][p.id],
            criteria=[
                CriterionOut(
                    label=texts.label(c, needs, language),
                    result=c.result,
                    detail=texts.after_colon(texts.detail(c, p, needs, language)),
                    preferred=c.preferred,
                )
                for c in match.criteria
            ],
            price=texts.price(p, language),
            **p.model_dump(
                include={
                    "use_case",
                    "setting",
                    "payload_kg",
                    "runtime_hours",
                    "lift",
                    "languages",
                    "lead_time_weeks",
                    "use_case_ms",
                    "category_ms",
                }
            ),
        )

    explanation = []
    if state.get("message") and shown:
        lines = texts.explain_unmet(matches, needs, language)
        explanation = [ExplanationOut(kind=kind, text=text) for kind, text in lines]
    relaxed, dropped = _relaxed(matches, needs) if explanation else (None, [])
    return RecommendationOut(
        status=status,
        outcome=state["outcome"],
        language=language,
        message=state.get("message"),
        lead=texts.lead(shown[0], needs, language) if status == "recommended" else None,
        request=request if status != "refused" else None,
        requirements=requirements(needs, state.get("basis", {}), language) if reviewed else [],
        needs=needs if reviewed else None,
        products=[product(m) for m in shown],
        explanation=explanation,
        relaxed=relaxed,
        relaxed_without=[texts.label(c, needs, language) for c in dropped],
        quick_replies=[
            QuickReplyOut(key=k, label=names[language]) for k, (names, _) in purposes.current().quick_replies().items()
        ]
        if status == "clarifying"
        else [],
    )


def requirements(needs: Needs, basis: dict, language: str) -> list[RequirementOut]:
    """How the request was read, so the user can correct it."""
    # Any product gives the list of conditions. Only the labels are used here.
    everything = Needs.model_validate({**needs.model_dump(), "assumed": []})
    blank = Product.model_construct(
        primary_tags=[], related_tags=[], setting="", payload_kg=0, runtime_hours=0, lift=False, languages=[],
        price_min=0, price_max=0, lead_time_weeks=0, category="", use_case="",
    )  # fmt: skip
    rows = []
    for c in check(blank, everything):
        assumed = c.requirement in needs.assumed
        state = "assumed" if assumed else "preferred" if c.preferred else "stated"
        rows.append(
            RequirementOut(
                key=c.requirement,
                tags=list(c.tags),
                label=texts.label(c, needs, language),
                state=state,
                basis=basis.get(c.requirement) if assumed else None,
            )
        )
    return rows


def _relaxed(matches: list[Match], needs: Needs) -> tuple[Needs | None, list[Criterion]]:
    """The same search without the conditions that no suitable product is known to meet, and those conditions."""
    candidates = [m for m in matches if m.serves_purpose]
    failed = [
        row[0]
        for row in zip(*(m.criteria for m in candidates), strict=True)
        if row[0].requirement != Requirement.PURPOSE
        and not row[0].preferred
        and all(c.result != Result.MET for c in row)
    ]
    if not failed:
        return None, []
    fields = {
        Requirement.SETTING: "setting", Requirement.PAYLOAD: "min_payload_kg", Requirement.RUNTIME: "min_runtime_hours",
        Requirement.LIFT: "lift_required", Requirement.BUDGET: "max_budget_rm",
        Requirement.LEAD_TIME: "max_lead_time_weeks",
    }  # fmt: skip
    changes = {fields[c.requirement]: None for c in failed if c.requirement in fields}
    if any(c.requirement == Requirement.LANGUAGES for c in failed):
        changes["languages"] = []
    changes["unsupported"] = [p for p in needs.unsupported if p not in {c.phrase for c in failed}]
    return needs.model_copy(update=changes), failed


def _summary(result: RecommendationOut) -> str:
    lines = [result.message] if result.message else []
    lines += [e.text for e in result.explanation]
    lines += [f"{p.name} ({p.match}): {p.count}. {p.reason}" for p in result.products]
    return "\n".join(lines)
