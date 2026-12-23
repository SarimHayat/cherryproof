import uuid
from enum import StrEnum
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, Confidence, RecordMixin, choice


class ComponentName(StrEnum):
    SKILLS = "skills"
    SEMANTIC = "semantic"
    EXPERIENCE = "experience"
    TFIDF = "tfidf"


class Embedding(RecordMixin, Base):
    """Cached sentence vectors: the same text and model never need computing twice.

    Each belongs to one job or candidate and is deleted with it.
    """

    __tablename__ = "embeddings"
    __table_args__ = (
        UniqueConstraint("candidate_id", "model_name", "content_hash"),
        UniqueConstraint("job_id", "model_name", "content_hash"),
        CheckConstraint("num_nonnulls(candidate_id, job_id) = 1", name="one_owner"),
        # Four bytes per float32 value.
        CheckConstraint("octet_length(vector) = dimensions * 4", name="vector_size"),
        CheckConstraint("dimensions > 0", name="dimensions_positive"),
    )

    candidate_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE")
    )
    job_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    content_hash: Mapped[str] = mapped_column(String(64))
    model_name: Mapped[str] = mapped_column(String(200))
    dimensions: Mapped[int]
    vector: Mapped[bytes]


class MatchResult(RecordMixin, Base):
    """One scoring run. Older runs are kept, so a candidate has a matching history."""

    __tablename__ = "match_results"
    __table_args__ = (
        CheckConstraint("final_score BETWEEN 0 AND 1", name="final_score_range"),
        Index(None, "job_id", "final_score"),
        # Makes sure a candidate can never appear twice in the ranking for a job.
        Index(
            "uq_match_results_current",
            "job_id",
            "candidate_id",
            unique=True,
            postgresql_where=text("is_current"),
        ),
    )

    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    final_score: Mapped[float]
    # The exact weights and engine version, so an old score can still be explained.
    weights: Mapped[dict[str, Any]] = mapped_column(JSONB)
    engine_version: Mapped[str] = mapped_column(String(32))
    confidence: Mapped[Confidence] = mapped_column(choice(Confidence, "confidence"))
    confidence_reasons: Mapped[list[str]] = mapped_column(JSONB)
    # False once a newer result for the same job and candidate exists.
    is_current: Mapped[bool] = mapped_column(default=True)
    # Set when the job or candidate changed after this score was calculated.
    is_stale: Mapped[bool] = mapped_column(default=False)

    components: Mapped[list["MatchComponent"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True
    )


class MatchComponent(RecordMixin, Base):
    __tablename__ = "match_components"
    __table_args__ = (
        UniqueConstraint("match_result_id", "component"),
        CheckConstraint("score BETWEEN 0 AND 1", name="score_range"),
        CheckConstraint("weight BETWEEN 0 AND 1", name="weight_range"),
        # "Not applicable" must be an empty score. A zero would look like a bad match.
        CheckConstraint("is_applicable = (score IS NOT NULL)", name="score_when_applicable"),
    )

    match_result_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("match_results.id", ondelete="CASCADE")
    )
    component: Mapped[ComponentName] = mapped_column(choice(ComponentName, "component"))
    is_applicable: Mapped[bool] = mapped_column(default=True)
    score: Mapped[float | None]
    weight: Mapped[float]
    explanation: Mapped[dict[str, Any]] = mapped_column(JSONB)


class ScoringSettings(RecordMixin, Base):
    """A recruiter's own weights, as percentages. Without a row, the defaults apply."""

    __tablename__ = "scoring_settings"
    __table_args__ = (
        CheckConstraint("least(skills, semantic, experience, tfidf) >= 0", name="not_negative"),
        CheckConstraint("skills + semantic + experience + tfidf = 100", name="total_is_100"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    skills: Mapped[int]
    semantic: Mapped[int]
    experience: Mapped[int]
    tfidf: Mapped[int]
