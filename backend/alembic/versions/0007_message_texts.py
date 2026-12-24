"""message texts

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-24 23:30:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KINDS = ("first_contact", "interview", "interview_no_date", "offer", "rejection")


def upgrade() -> None:
    now = sa.text("now()")
    kind = sa.Enum(*KINDS, name="kind", native_enum=False, create_constraint=True, length=32)
    op.create_table(
        "message_texts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("kind", kind, nullable=False),
        sa.Column("subject", sa.String(), nullable=False),
        sa.Column("body", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now, nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_message_texts")),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_message_texts_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("user_id", "kind", name=op.f("uq_message_texts_user_id_kind")),
        sa.CheckConstraint(
            "char_length(subject) <= 200", name=op.f("ck_message_texts_subject_length")
        ),
        sa.CheckConstraint("char_length(body) <= 2000", name=op.f("ck_message_texts_body_length")),
    )


def downgrade() -> None:
    op.drop_table("message_texts")
