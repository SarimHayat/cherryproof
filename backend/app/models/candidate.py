import uuid
from datetime import date, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, DatePrecision, EvidenceMixin, RecordMixin, choice
from app.models.skill import Skill


class ResumeStatus(StrEnum):
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    PROCESSED = "processed"
    NEEDS_OCR = "needs_ocr"
    FAILED = "failed"


class Decision(StrEnum):
    SHORTLIST = "shortlist"
    MAYBE = "maybe"
    NO = "no"


class Candidate(RecordMixin, Base):
    """Every detail is optional: what a resume does not say stays empty."""

    __tablename__ = "candidates"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    full_name: Mapped[str | None] = mapped_column(String(200))
    email: Mapped[str | None] = mapped_column(String(320))
    phone: Mapped[str | None] = mapped_column(String(50))
    location: Mapped[str | None] = mapped_column(String(200))
    summary: Mapped[str | None]
    # For each detail above: its evidence, confidence and source.
    field_evidence: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )

    resumes: Mapped[list["Resume"]] = relationship(
        cascade="all, delete", passive_deletes=True, order_by="Resume.created_at"
    )
    skills: Mapped[list["CandidateSkill"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True
    )
    education: Mapped[list["Education"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True
    )
    work_experience: Mapped[list["WorkExperience"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True
    )


class Resume(RecordMixin, Base):
    __tablename__ = "resumes"
    __table_args__ = (
        # Catches duplicate uploads, but lets two recruiters hold the same file.
        UniqueConstraint("owner_id", "sha256"),
        CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name="sha256_format"),
        CheckConstraint("size_bytes > 0", name="size_positive"),
    )

    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    # Empty until processing has created or found the candidate.
    candidate_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    original_filename: Mapped[str] = mapped_column(String(255))
    storage_key: Mapped[str] = mapped_column(String(255), unique=True)
    sha256: Mapped[str] = mapped_column(String(64))
    content_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int]
    status: Mapped[ResumeStatus] = mapped_column(
        choice(ResumeStatus, "status"), default=ResumeStatus.UPLOADED, index=True
    )
    error_code: Mapped[str | None] = mapped_column(String(64))
    extracted_text: Mapped[str | None]
    processed_at: Mapped[datetime | None]
    page_count: Mapped[int | None]
    used_ocr: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    # Counts tries, so a file that crashes the program is not retried forever.
    attempts: Mapped[int] = mapped_column(default=0, server_default=text("0"))


class CandidateSkill(EvidenceMixin, RecordMixin, Base):
    __tablename__ = "candidate_skills"
    __table_args__ = (UniqueConstraint("candidate_id", "skill_id"),)

    candidate_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("candidates.id", ondelete="CASCADE"))
    skill_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("skills.id", ondelete="CASCADE"), index=True
    )

    skill: Mapped[Skill] = relationship(lazy="joined")


class Education(EvidenceMixin, RecordMixin, Base):
    __tablename__ = "education"
    __table_args__ = (CheckConstraint("end_date >= start_date", name="dates_in_order"),)

    candidate_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    institution: Mapped[str | None] = mapped_column(String(255))
    degree: Mapped[str | None] = mapped_column(String(255))
    field_of_study: Mapped[str | None] = mapped_column(String(255))
    start_date: Mapped[date | None]
    end_date: Mapped[date | None]
    date_precision: Mapped[DatePrecision | None] = mapped_column(
        choice(DatePrecision, "date_precision")
    )


class WorkExperience(EvidenceMixin, RecordMixin, Base):
    __tablename__ = "work_experience"
    __table_args__ = (
        CheckConstraint("end_date >= start_date", name="dates_in_order"),
        CheckConstraint("NOT (is_current AND end_date IS NOT NULL)", name="current_has_no_end"),
    )

    candidate_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str | None] = mapped_column(String(255))
    company: Mapped[str | None] = mapped_column(String(255))
    start_date: Mapped[date | None]
    end_date: Mapped[date | None]
    date_precision: Mapped[DatePrecision | None] = mapped_column(
        choice(DatePrecision, "date_precision")
    )
    is_current: Mapped[bool] = mapped_column(default=False)
    description: Mapped[str | None]


class Application(RecordMixin, Base):
    """Links a candidate to a job they are being considered for."""

    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("job_id", "candidate_id"),)

    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    applied_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)


class CandidateDecision(RecordMixin, Base):
    """What the recruiter decided about a candidate for one job. Only a person sets this."""

    __tablename__ = "candidate_decisions"
    __table_args__ = (UniqueConstraint("job_id", "candidate_id"),)

    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    decision: Mapped[Decision] = mapped_column(choice(Decision, "decision"))
