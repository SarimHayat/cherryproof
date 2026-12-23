from fastapi import APIRouter, Request

from app.api.deps import CurrentUser, DbSession
from app.schemas.assistant import Answer, AssistantQuestion
from app.schemas.errors import ErrorResponse
from app.services import assistant

router = APIRouter(
    prefix="/assistant", tags=["assistant"], responses={401: {"model": ErrorResponse}}
)


@router.post("/query")
def ask(question: AssistantQuestion, request: Request, user: CurrentUser, db: DbSession) -> Answer:
    """Answer a question from your own records. Questions and answers are not stored."""
    return assistant.answer(db, user.id, question, request.app.state.question_model)
