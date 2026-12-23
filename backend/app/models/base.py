"""Shared building blocks for every table."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, Enum, MetaData, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    # Predictable constraint names, so later migrations can refer to them.
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )
    type_annotation_map = {datetime: DateTime(timezone=True)}


class RecordMixin:
    """UUID key plus timestamps. UUIDs do not reveal how many records exist."""

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


def choice(enum: type[StrEnum], name: str) -> Enum:
    """Store an enum as text with a CHECK constraint, which is easier to extend than a PG enum."""
    return Enum(
        enum,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=32,
        values_callable=lambda members: [member.value for member in members],
    )


class Confidence(StrEnum):
    """Rule-based confidence in an extracted value. Not a probability."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Source(StrEnum):
    """Whether a value came from a document or from the recruiter."""

    EXTRACTED = "extracted"
    EDITED = "edited"


class DatePrecision(StrEnum):
    """Whether a resume gave months or only years. Stored dates always use the first day."""

    MONTH = "month"
    YEAR = "year"


class EvidenceMixin:
    """Where a value came from. Evidence is the text it was read from, if any."""

    evidence: Mapped[str | None]
    confidence: Mapped[Confidence | None] = mapped_column(choice(Confidence, "confidence"))
    source: Mapped[Source] = mapped_column(choice(Source, "source"), default=Source.EXTRACTED)
