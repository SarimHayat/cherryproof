from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.models import MessageKind
from app.schemas.errors import ErrorResponse
from app.schemas.messages import MessageList, MessageResponse, MessageWording
from app.services import messages

router = APIRouter(
    prefix="/settings/messages", tags=["messages"], responses={401: {"model": ErrorResponse}}
)


@router.get("")
def get_messages(user: CurrentUser, db: DbSession) -> MessageList:
    """The texts for messages to candidates, as this recruiter wants them."""
    return MessageList(messages=messages.get_all(db, user.id))


@router.put("/{kind}")
def change_message(
    kind: MessageKind, wording: MessageWording, user: CurrentUser, db: DbSession
) -> MessageResponse:
    """Change the text for one kind of message. Nothing is sent to anyone."""
    return messages.save(db, user.id, kind, wording)
