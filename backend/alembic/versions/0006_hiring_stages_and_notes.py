"""hiring stages and notes

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-24 23:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _stage(*, nullable: bool) -> sa.Column:
    stages = ("shortlisted", "contacted", "interview", "offer", "hired", "not_selected")
    kind = sa.Enum(*stages, name="stage", native_enum=False, create_constraint=True, length=32)
    return sa.Column("stage", kind, nullable=nullable)


def _shared(table: str) -> list[sa.Column | sa.Constraint]:
    """What both tables have: their key, their dates, and the job and candidate they are about."""
    now = sa.text("now()")
    return [
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("candidate_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now, nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{table}")),
        sa.ForeignKeyConstraint(
            ["job_id"], ["jobs.id"], name=op.f(f"fk_{table}_job_id_jobs"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["candidate_id"],
            ["candidates.id"],
            name=op.f(f"fk_{table}_candidate_id_candidates"),
            ondelete="CASCADE",
        ),
    ]


def upgrade() -> None:
    op.create_table(
        "hiring_progress",
        *_shared("hiring_progress"),
        _stage(nullable=False),
        sa.Column("since", sa.DateTime(timezone=True), nullable=False),
        sa.Column("interview_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint(
            "job_id", "candidate_id", name=op.f("uq_hiring_progress_job_id_candidate_id")
        ),
    )
    op.create_index(op.f("ix_hiring_progress_candidate_id"), "hiring_progress", ["candidate_id"])
    op.create_table(
        "hiring_entries",
        *_shared("hiring_entries"),
        sa.Column("note", sa.String(), nullable=True),
        _stage(nullable=True),
        sa.CheckConstraint(
            "(note IS NULL) <> (stage IS NULL)", name=op.f("ck_hiring_entries_note_or_move")
        ),
        sa.CheckConstraint("char_length(note) <= 2000", name=op.f("ck_hiring_entries_note_length")),
    )
    op.create_index(op.f("ix_hiring_entries_candidate_id"), "hiring_entries", ["candidate_id"])
    op.create_index(op.f("ix_hiring_entries_job_id"), "hiring_entries", ["job_id"])


def downgrade() -> None:
    op.drop_table("hiring_entries")
    op.drop_table("hiring_progress")
