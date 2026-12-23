import uuid
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, EvidenceMixin, RecordMixin, choice


class JobStatus(StrEnum):
    DRAFT = "draft"
    OPEN = "open"
    CLOSED = "closed"


class RequirementKind(StrEnum):
    SKILL = "skill"
    EXPERIENCE = "experience"
    EDUCATION = "education"
    RESPONSIBILITY = "responsibility"
    TECHNICAL = "technical"


class Importance(StrEnum):
    REQUIRED = "required"
    PREFERRED = "preferred"


class Job(RecordMixin, Base):
    __tablename__ = "jobs"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str]
    status: Mapped[JobStatus] = mapped_column(choice(JobStatus, "status"), default=JobStatus.DRAFT)

    requirements: Mapped[list["JobRequirement"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True
    )


class JobRequirement(EvidenceMixin, RecordMixin, Base):
    __tablename__ = "job_requirements"
    __table_args__ = (
        CheckConstraint("minimum_years BETWEEN 0 AND 60", name="minimum_years_range"),
    )

    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    kind: Mapped[RequirementKind] = mapped_column(choice(RequirementKind, "kind"))
    importance: Mapped[Importance] = mapped_column(choice(Importance, "importance"))
    text: Mapped[str]
    # Empty when the requirement is not a skill, or names one we do not know yet.
    skill_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("skills.id", ondelete="SET NULL"), index=True
    )
    minimum_years: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
