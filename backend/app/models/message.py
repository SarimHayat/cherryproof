import uuid
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, RecordMixin, choice


class MessageKind(StrEnum):
    """What a recruiter writes to a candidate about, in the order it usually happens."""

    FIRST_CONTACT = "first_contact"
    INTERVIEW = "interview"
    INTERVIEW_NO_DATE = "interview_no_date"
    OFFER = "offer"
    REJECTION = "rejection"


class MessageText(RecordMixin, Base):
    """A recruiter's own wording for one kind of message. Without a row, the original applies."""

    __tablename__ = "message_texts"
    __table_args__ = (
        UniqueConstraint("user_id", "kind"),
        CheckConstraint("char_length(subject) <= 200", name="subject_length"),
        CheckConstraint("char_length(body) <= 2000", name="body_length"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[MessageKind] = mapped_column(choice(MessageKind, "kind"))
    subject: Mapped[str]
    body: Mapped[str]
