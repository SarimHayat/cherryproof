import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, RecordMixin, choice


class HiringStage(StrEnum):
    """In the order people go through them. Anyone can leave at any point."""

    SHORTLISTED = "shortlisted"
    CONTACTED = "contacted"
    INTERVIEW = "interview"
    OFFER = "offer"
    HIRED = "hired"
    NOT_SELECTED = "not_selected"


class HiringProgress(RecordMixin, Base):
    """How far someone on the shortlist is for one job. No row means that nothing happened yet.

    This is apart from the decision, so that a stage is not lost when a decision is taken back.
    """

    __tablename__ = "hiring_progress"
    __table_args__ = (UniqueConstraint("job_id", "candidate_id"),)

    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    stage: Mapped[HiringStage] = mapped_column(choice(HiringStage, "stage"))
    since: Mapped[datetime]
    interview_at: Mapped[datetime | None]


class HiringEntry(RecordMixin, Base):
    """One line in the history of a candidate and a job: a note, or a move to another stage."""

    __tablename__ = "hiring_entries"
    __table_args__ = (
        CheckConstraint("(note IS NULL) <> (stage IS NULL)", name="note_or_move"),
        CheckConstraint("char_length(note) <= 2000", name="note_length"),
    )

    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    note: Mapped[str | None]
    stage: Mapped[HiringStage | None] = mapped_column(choice(HiringStage, "stage"))
