from typing import Annotated

from fastapi import APIRouter, Depends

from app.ai.gemini import AiError, Embedder, Llm, get_embedder, get_llm
from app.api.deps import Db, SignedInCaller
from app.core.errors import AppError
from app.schemas.api import AnswerOut, QuestionIn
from app.services.questions import ask

router = APIRouter(prefix="/api/questions", tags=["questions"])


def ai_services() -> tuple[Llm, Embedder]:
    try:
        return get_llm(), get_embedder()
    except AiError as exc:
        raise AppError(503, "ai_unavailable", str(exc)) from exc


@router.post("")
def ask_question(
    body: QuestionIn, caller: SignedInCaller, db: Db, ai: Annotated[tuple[Llm, Embedder], Depends(ai_services)]
) -> AnswerOut:
    """For signed-in accounts. The role decides which documents are searched."""
    return ask(db, *ai, caller, body.question, body.document_ids)
