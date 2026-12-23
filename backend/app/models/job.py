import uuid
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import CheckConstraint, Column, ForeignKey, Numeric, String, Table, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, EvidenceMixin, RecordMixin, choice
from app.models.skill import Skill


class JobStatus(StrEnum):
    DRAFT = "draft"
    OPEN = "open"
    CLOSED = "closed"


class RequirementKind(StrEnum):
    SKILL = "skill"
    EXPERIENCE = "experience"
    EDUCATION = "education"
    RESPONSIBILITY = "responsibility"
    TECHNICAL = "technical"  # technical and other requirements that fit nowhere else


class Importance(StrEnum):
    REQUIRED = "required"
    PREFERRED = "preferred"


# Several skills on one requirement are alternatives: having any one of them is enough.
job_requirement_skills = Table(
    "job_requirement_skills",
    Base.metadata,
    Column(
        "requirement_id", ForeignKey("job_requirements.id", ondelete="CASCADE"), primary_key=True
    ),
    Column("skill_id", ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True, index=True),
)


class Job(RecordMixin, Base):
    __tablename__ = "jobs"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str]
    status: Mapped[JobStatus] = mapped_column(choice(JobStatus, "status"), default=JobStatus.DRAFT)
    # True after the description was edited, until the requirements are read from it again.
    requirements_outdated: Mapped[bool] = mapped_column(server_default=text("false"))

    requirements: Mapped[list["JobRequirement"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="JobRequirement.position"
    )


class JobRequirement(EvidenceMixin, RecordMixin, Base):
    __tablename__ = "job_requirements"
    __table_args__ = (
        CheckConstraint("minimum_years BETWEEN 0 AND 60", name="minimum_years_range"),
    )

    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    kind: Mapped[RequirementKind] = mapped_column(choice(RequirementKind, "kind"))
    importance: Mapped[Importance] = mapped_column(choice(Importance, "importance"))
    position: Mapped[int] = mapped_column(server_default=text("0"))
    minimum_years: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    text: Mapped[str]

    skills: Mapped[list[Skill]] = relationship(
        secondary=job_requirement_skills, order_by=Skill.name, passive_deletes=True
    )
