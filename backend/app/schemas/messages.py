from pydantic import BaseModel, ConfigDict, Field

from app.models import MessageKind
from app.schemas.text import line, paragraph


class MessageWording(BaseModel):
    """The page puts the details of a candidate in place of these words:
    [Name], [Job], [Interview time] and [My name]."""

    model_config = ConfigDict(from_attributes=True)

    subject: line(200)
    body: paragraph(2000)


class MessageResponse(MessageWording):
    kind: MessageKind
    original: MessageWording = Field(description="The wording that Cherryproof comes with")


class MessageList(BaseModel):
    messages: list[MessageResponse] = Field(description="One of every kind, always in this order")
