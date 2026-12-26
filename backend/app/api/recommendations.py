from typing import Annotated

from fastapi import APIRouter, Depends

from app.ai.gemini import AiError, Llm, get_llm
from app.api.deps import CurrentUser, Db
from app.core.errors import AppError
from app.schemas.api import RecommendationIn, RecommendationOut
from app.services.recommendations import recommend

router = APIRouter(prefix="/api/recommendations", tags=["recommendations"])


def language_model() -> Llm:
    try:
        return get_llm()
    except AiError as exc:
        raise AppError(503, "ai_unavailable", str(exc)) from exc


@router.post("")
def recommend_products(
    body: RecommendationIn, user: CurrentUser, db: Db, llm: Annotated[Llm, Depends(language_model)]
) -> RecommendationOut:
    """Open to both roles."""
    return recommend(db, llm, user, body.need, body.clarification_of)
