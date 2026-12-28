from typing import Annotated

from fastapi import APIRouter, Depends

from app.ai.gemini import AiError, Embedder, Llm, get_embedder, get_llm
from app.api.deps import ConsentedUser, Db
from app.core.errors import ai_failure
from app.schemas.api import AnswerOut, QuestionIn
from app.services.questions import ask

router = APIRouter(prefix="/api/questions", tags=["questions"])


def ai_services() -> tuple[Llm, Embedder]:
    try:
        return get_llm(), get_embedder()
    except AiError as exc:
        raise ai_failure(exc.code) from exc


@router.post("")
def ask_question(
    body: QuestionIn, user: ConsentedUser, db: Db, ai: Annotated[tuple[Llm, Embedder], Depends(ai_services)]
) -> AnswerOut:
    """For both roles. The role decides which documents are searched."""
    return ask(db, *ai, user, body.question, body.document_ids)
