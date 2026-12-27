from typing import Annotated

from fastapi import APIRouter, Depends

from app.ai.gemini import AiError, Llm, get_llm
from app.api.deps import AnyCaller, Db
from app.core.errors import AppError
from app.schemas.api import RecommendationIn, RecommendationOut, RequirementsIn
from app.services.recommendations import recalculate, recommend

router = APIRouter(prefix="/api/recommendations", tags=["recommendations"])


def language_model() -> Llm:
    try:
        return get_llm()
    except AiError as exc:
        raise AppError(503, "ai_unavailable", str(exc)) from exc


@router.post("")
def recommend_products(
    body: RecommendationIn, caller: AnyCaller, db: Db, llm: Annotated[Llm, Depends(language_model)]
) -> RecommendationOut:
    """Public: no login needed. Visitors have tighter limits."""
    return recommend(db, llm, caller, body.need, body.clarification_of, body.category)


@router.post("/{reference}/requirements")
def change_requirements(reference: str, body: RequirementsIn, caller: AnyCaller, db: Db) -> RecommendationOut:
    """Rank again after the user corrected the requirements. Only the browser or account that asked can do this."""
    return recalculate(db, caller, reference, body.needs)
