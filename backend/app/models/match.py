import uuid
from enum import StrEnum
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, RecordMixin, choice


class ComponentName(StrEnum):
    SKILLS = "skills"
    SEMANTIC = "semantic"
    EXPERIENCE = "experience"
    TFIDF = "tfidf"


class Embedding(RecordMixin, Base):
    """Cached sentence vectors: the same text and model never need computing twice."""

    __tablename__ = "embeddings"
    __table_args__ = (
        UniqueConstraint("content_hash", "model_name"),
        # Four bytes per float32 value.
        CheckConstraint("octet_length(vector) = dimensions * 4", name="vector_size"),
        CheckConstraint("dimensions > 0", name="dimensions_positive"),
    )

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
    )

    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    final_score: Mapped[float]
    # The exact weights and engine version, so an old score can still be explained.
    weights: Mapped[dict[str, Any]] = mapped_column(JSONB)
    engine_version: Mapped[str] = mapped_column(String(32))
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
