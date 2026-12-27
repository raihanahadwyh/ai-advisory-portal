"""Recommends catalogue products for one need and records the outcome."""

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.ai.gemini import Llm
from app.ai.recommender import texts
from app.ai.recommender.catalogue import Product, load_catalogue
from app.ai.recommender.graph import RecommendState, build_graph
from app.ai.recommender.ranking import Match
from app.ai.workflow import Trace
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.privacy import mask_identifiers
from app.database.models import ProductRecord, QueryLog, User
from app.schemas.api import ProductOut, RecommendationOut
from app.services.query_log import check_rate, logged_request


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


def recommend(db: Session, llm: Llm, user: User, need: str, clarification_of: int | None) -> RecommendationOut:
    check_rate(user)
    need = mask_identifiers(need.strip())
    parent = _pending_request(db, user, clarification_of) if clarification_of else None
    request = f"{parent.question}\n{need}" if parent else need
    parent_id = parent.id if parent else None

    trace = Trace()
    with logged_request(
        db, "recommendation", user, need, llm.name, trace, {"prompt_version": f"recommend-{texts.VERSION}"}
    ) as entry:
        entry.parent_id = parent_id
        state = run_workflow(db, llm, request, parent is not None, trace)
        result = to_result(state)
        entry.status, entry.language = result.status, result.language
        entry.answer = _summary(result)
        entry.sources = [
            {"product": p.id, "name": p.name, "match": "exact" if p in result.exact else "partial"}
            for p in result.exact + result.partial
        ]
        entry.details = {
            "needs": state["understanding"].model_dump(mode="json", exclude={"question"}),
            "scores": {m.product.id: m.score for m in state.get("matches", [])},
        }
    if result.status == "clarifying":
        result.clarification_id = entry.id
    return result


def _pending_request(db: Session, user: User, log_id: int) -> QueryLog:
    """Only the same user's own unanswered request can be continued."""
    entry = db.get(QueryLog, log_id)
    if entry is None or entry.user_id != user.id or entry.status != "clarifying":
        raise AppError(404, "not_found", "That request can no longer be continued. Please start again.")
    return entry


def to_result(state: RecommendState) -> RecommendationOut:
    language, needs, matches = state["language"], state["understanding"], state.get("matches", [])

    def product(match: Match) -> ProductOut:
        p = match.product
        return ProductOut(
            id=p.id,
            name=p.name,
            category=p.category,
            reason=state["reasons"][p.id],
            met=texts.met(match, needs, language),
            price=texts.price(p, language),
            lead_time_weeks=p.lead_time_weeks,
            unmet=[texts.shortfall(r, match, needs, language) for r in match.unmet],
            unmet_preferences=[texts.shortfall(r, match, needs, language) for r in match.unmet_preferences],
            **p.model_dump(include={"use_case", "setting", "payload_kg", "runtime_hours", "lift", "languages"}),
        )

    return RecommendationOut(
        status=state["status"],
        language=language,
        message=state.get("message"),
        understood=texts.understood(needs, language) if matches else [],
        exact=[product(m) for m in matches if m.exact],
        partial=[product(m) for m in matches if not m.exact],
    )


def _summary(result: RecommendationOut) -> str:
    lines = [result.message] if result.message else []
    lines += [f"{p.name}: {p.reason}" for p in result.exact]
    lines += [f"{p.name} (partial): {p.reason} {'; '.join(p.unmet)}" for p in result.partial]
    return "\n".join(lines)
