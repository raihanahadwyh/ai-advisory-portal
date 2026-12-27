"""Recommends catalogue products for one need and records the outcome."""

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.ai.gemini import Llm
from app.ai.recommender import texts
from app.ai.recommender.catalogue import Product, load_catalogue
from app.ai.recommender.graph import RecommendState, build_graph
from app.ai.recommender.ranking import Match, MatchClass, Needs, Requirement, Result, check
from app.ai.workflow import Trace
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.privacy import mask_identifiers
from app.database.models import ProductRecord, QueryLog
from app.schemas.api import (
    ConsideredOut,
    CriterionOut,
    ExplanationOut,
    ProductOut,
    QuickReplyOut,
    RecommendationOut,
    RequirementOut,
)
from app.services.callers import Caller
from app.services.query_log import check_rate, check_recalculation_rate, logged_request, own_entry


def sync_catalogue(db: Session) -> None:
    """The CSV is the source of truth, so the table is replaced at every start."""
    settings = get_settings()
    products = load_catalogue(settings.catalogue_file, settings.product_tags_file)
    db.execute(delete(ProductRecord))
    db.add_all(ProductRecord(**product.model_dump(mode="json")) for product in products)
    db.commit()


def all_products(db: Session) -> list[Product]:
    return [Product.model_validate(r) for r in db.scalars(select(ProductRecord).order_by(ProductRecord.id))]


def run_workflow(db: Session, llm: Llm, request: str, already_asked: bool, trace: Trace) -> RecommendState:
    graph = build_graph(llm, all_products(db))
    return graph.invoke({"request": request, "already_asked": already_asked, "trace": trace})


def recommend(
    db: Session, llm: Llm, caller: Caller, need: str, clarification_of: str | None = None, category: str | None = None
) -> RecommendationOut:
    parent = own_entry(db, caller, clarification_of) if clarification_of else None
    if parent is not None and parent.status != "clarifying":
        raise AppError(404, "not_found", "That request can no longer be continued. Please start again.")
    if category is not None and (parent is None or category not in texts.CATEGORIES):
        raise AppError(422, "invalid_request", "Choose one of the suggested replies.")
    check_rate(db, caller)
    need = mask_identifiers(need.strip())
    request = f"{parent.question}\n{need}" if parent else need
    trace = Trace()
    if category is None:
        return _answer(db, llm, caller, need, request, trace, parent, None)
    # A quick reply names known purposes, so nothing has to be interpreted again.
    needs = Needs.model_validate(parent.details["needs"])
    needs.tags = list(texts.CATEGORIES[category][1])
    needs.any_purpose = len(needs.tags) > 1
    preset = {"needs": needs, "language": parent.language, "basis": parent.details.get("basis", {})}
    return _answer(db, llm, caller, need, request, trace, parent, preset)


def recalculate(db: Session, caller: Caller, reference: str, needs: Needs) -> RecommendationOut:
    """Apply the user's corrections. Rules only: no AI call, so the result is immediate and repeatable."""
    check_recalculation_rate(caller)
    parent = own_entry(db, caller, reference)
    if parent.kind != "recommendation" or "needs" not in parent.details:
        raise AppError(404, "not_found", "That request can no longer be continued. Please start again.")
    if not needs.tags:
        raise AppError(422, "purpose_needed", "Choose at least one purpose.")
    before = Needs.model_validate(parent.details["needs"])
    # These are the user's own earlier words. New ones are not accepted, because nobody would have checked them.
    needs.unsupported = [p for p in needs.unsupported if p in before.unsupported]
    needs.tags = list(dict.fromkeys(needs.tags))
    needs.any_purpose = needs.any_purpose and len(needs.tags) > 1
    preset = {
        "needs": needs, "language": parent.language or "ms", "basis": parent.details.get("basis", {}),
        "use_model": False,
    }  # fmt: skip
    request = parent.details.get("request", parent.question)
    return _answer(db, None, caller, request, request, Trace(), parent, preset)


def _answer(
    db: Session, llm: Llm | None, caller: Caller, need: str, request: str, trace: Trace, parent: QueryLog | None,
    preset: dict | None,
) -> RecommendationOut:  # fmt: skip
    parent_id = parent.id if parent else None
    version = {"prompt_version": f"recommend-{texts.VERSION}"}
    with logged_request(db, "recommendation", caller, need, llm.name if llm else None, trace, version) as entry:
        entry.parent_id = parent_id
        if preset is None:
            state = run_workflow(db, llm, request, parent is not None, trace)
        else:
            graph = build_graph(llm, all_products(db))
            state = graph.invoke({"request": request, "already_asked": True, "trace": trace, **preset})
        result = to_result(state, request)
        entry.status, entry.language = result.status, result.language
        entry.answer = _summary(result)
        entry.sources = [{"product": p.id, "name": p.name, "match": p.match} for p in result.products]
        entry.details = {
            "request": request,
            "outcome": result.outcome,
            "needs": state["needs"].model_dump(mode="json"),
            "basis": {str(k): v for k, v in state.get("basis", {}).items()},
            "edited_by_user": preset is not None and llm is None,
            # Every shown class can be traced to these results.
            "checks": {
                m.product.id: {
                    "class": m.match,
                    "score": m.score,
                    "results": [
                        f"{c.requirement}{':' + '+'.join(c.tags) if c.tags else ''}={c.result}" for c in m.criteria
                    ],
                }
                for m in state.get("matches", [])
            },
        }
    result.reference = entry.reference
    return result


def to_result(state: RecommendState, request: str) -> RecommendationOut:
    language, needs, status = state["language"], state["needs"], state["status"]
    matches, shown = state.get("matches", []), state.get("shown", [])
    reviewed = status in ("recommended", "no_match") and bool(needs.tags)

    def product(match: Match) -> ProductOut:
        p = match.product
        return ProductOut(
            id=p.id,
            name=p.name,
            category=p.category,
            match=match.match,
            headline=texts.headline(match, needs, language),
            reason=state["reasons"][p.id],
            criteria=[
                CriterionOut(
                    label=texts.label(c, needs, language),
                    result=c.result,
                    detail=texts.detail(c, p, needs, language),
                    preferred=c.preferred,
                )
                for c in match.criteria
            ],
            price=texts.price(p, language),
            **p.model_dump(
                include={"use_case", "setting", "payload_kg", "runtime_hours", "lift", "languages", "lead_time_weeks"}
            ),
        )

    explanation = []
    if matches and not any(m.exact for m in shown):
        lines = texts.explain_unmet(matches, needs, language)
        explanation = [ExplanationOut(kind=kind, text=text) for kind, text in lines]
    hidden = [m for m in matches if m not in shown]
    return RecommendationOut(
        status=status,
        outcome=state["outcome"],
        language=language,
        message=state.get("message"),
        request=request if status != "refused" else None,
        requirements=requirements(needs, state.get("basis", {}), language) if reviewed else [],
        needs=needs if reviewed else None,
        products=[product(m) for m in shown],
        considered=[_considered(m, needs, language) for m in hidden][:4],
        explanation=explanation,
        relaxed=_relaxed(matches, needs) if explanation else None,
        not_checked=texts.not_checked(needs, language) if reviewed else [],
        quick_replies=[QuickReplyOut(key=k, label=names[language]) for k, (names, _) in texts.CATEGORIES.items()]
        if status == "clarifying" or state["outcome"] == "still_vague"
        else [],
    )


def _considered(match: Match, needs: Needs, language: str) -> ConsideredOut:
    p = match.product
    if match.match == MatchClass.EXCLUDED:
        first = next(c for c in match.criteria if c.requirement == Requirement.PURPOSE and not c.met)
        reason = texts.gap(first, p, needs, language)
    else:
        reason = texts.headline(match, needs, language).rstrip(".")
    return ConsideredOut(id=p.id, name=p.name, category=p.category, reason=f"{reason}.")


def requirements(needs: Needs, basis: dict, language: str) -> list[RequirementOut]:
    """How the request was read, so the user can correct it."""
    # Any product gives the list of conditions. Only the labels are used here.
    everything = Needs.model_validate({**needs.model_dump(), "assumed": []})
    blank = Product.model_construct(
        primary_tags=[], related_tags=[], setting="", payload_kg=0, runtime_hours=0, lift=False, languages=[],
        price_min=0, price_max=0, lead_time_weeks=0,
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


def _relaxed(matches: list[Match], needs: Needs) -> Needs | None:
    """The same search without the conditions that no suitable product is known to meet."""
    candidates = [m for m in matches if m.serves_purpose]
    if not candidates:
        return None
    failed = {
        row[0].requirement
        for row in zip(*(m.criteria for m in candidates), strict=True)
        if not row[0].preferred and all(c.result != Result.MET for c in row)
    } - {Requirement.PURPOSE}
    if not failed:
        return None
    fields = {
        Requirement.SETTING: "setting", Requirement.PAYLOAD: "min_payload_kg", Requirement.RUNTIME: "min_runtime_hours",
        Requirement.LIFT: "lift_required", Requirement.BUDGET: "max_budget_rm",
        Requirement.LEAD_TIME: "max_lead_time_weeks",
    }  # fmt: skip
    changes = {fields[r]: None for r in failed if r in fields}
    changes |= {"languages": []} if Requirement.LANGUAGES in failed else {}
    changes |= {"unsupported": []} if Requirement.UNSUPPORTED in failed else {}
    return needs.model_copy(update=changes)


def _summary(result: RecommendationOut) -> str:
    lines = [result.message] if result.message else []
    lines += [e.text for e in result.explanation]
    lines += [f"{p.name} ({p.match}): {p.headline} {p.reason}" for p in result.products]
    return "\n".join(lines)
