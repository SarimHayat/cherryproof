import uuid

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, RecordMixin


class Skill(RecordMixin, Base):
    __tablename__ = "skills"

    name: Mapped[str] = mapped_column(String(120), unique=True)
    category: Mapped[str] = mapped_column(String(60))


class SkillAlias(RecordMixin, Base):
    """Other spellings of a skill, such as "js" for JavaScript."""

    __tablename__ = "skill_aliases"
    __table_args__ = (CheckConstraint("alias = lower(alias)", name="alias_lowercase"),)

    skill_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("skills.id", ondelete="CASCADE"), index=True
    )
    alias: Mapped[str] = mapped_column(String(120), unique=True)
