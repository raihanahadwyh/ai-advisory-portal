from typing import Annotated

from fastapi import APIRouter, Depends

from app.ai.gemini import AiError, Llm, get_llm
from app.api.deps import ConsentedUser, Db
from app.core.errors import ai_failure
from app.schemas.api import RecommendationIn, RecommendationOut, RequirementsIn
from app.services.recommendations import recalculate, recommend

router = APIRouter(prefix="/api/recommendations", tags=["recommendations"])


def language_model() -> Llm:
    try:
        return get_llm()
    except AiError as exc:
        raise ai_failure(exc.code) from exc


@router.post("")
def recommend_products(
    body: RecommendationIn, user: ConsentedUser, db: Db, llm: Annotated[Llm, Depends(language_model)]
) -> RecommendationOut:
    """For both roles."""
    return recommend(db, llm, user, body.need, body.clarification_of, body.category)


@router.post("/{reference}/requirements")
def change_requirements(reference: str, body: RequirementsIn, user: ConsentedUser, db: Db) -> RecommendationOut:
    """Rank again after the user corrected the requirements. Only the account that asked can do this."""
    return recalculate(db, user, reference, body.needs)
