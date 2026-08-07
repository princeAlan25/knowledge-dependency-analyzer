"""add learner marks

Revision ID: c7e2d4a91f36
Revises: b3f81a9c47d2
Create Date: 2026-08-07 11:48:02.551903

Written by hand and read before applying.

`learner_mark` keeps a score as the teacher wrote it. The attempts derived from it are what
BKT reads, but the mark is the only form that can be shown back unchanged: 7 of 10 and 14 of
20 expand to different sequences and would read identically if recovered from the attempts.

`learner_attempt.order_observed` marks a sequence that was derived rather than witnessed. BKT
weighs later answers more heavily, so a mark of 5 out of 10 is consistent with a posterior
anywhere from 0.18 to 0.98 depending on an order nobody recorded. Existing rows default to
true because every attempt recorded before this migration came in one at a time, in order.
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "c7e2d4a91f36"
down_revision: str | None = "b3f81a9c47d2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "learner_attempt",
        sa.Column("order_observed", sa.Boolean(), nullable=False, server_default=sa.true()),
    )

    op.create_table(
        "learner_mark",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("learner_code", sa.String(length=64), nullable=False),
        sa.Column("component_id", sa.String(length=128), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("out_of", sa.Integer(), nullable=False),
        sa.Column("session_id", sa.String(length=64), nullable=False),
        sa.Column(
            "recorded_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("out_of BETWEEN 1 AND 100", name="ck_mark_out_of"),
        sa.CheckConstraint("score BETWEEN 0 AND out_of", name="ck_mark_score"),
        sa.ForeignKeyConstraint(["learner_code"], ["learner.code"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["component_id"], ["knowledge_component.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_learner_mark_learner_code"), "learner_mark", ["learner_code"], unique=False
    )
    op.create_index(
        op.f("ix_learner_mark_component_id"), "learner_mark", ["component_id"], unique=False
    )
    op.create_index(
        op.f("ix_learner_mark_session_id"), "learner_mark", ["session_id"], unique=False
    )
    op.create_index(
        op.f("ix_learner_mark_recorded_at"), "learner_mark", ["recorded_at"], unique=False
    )
    op.create_index(
        "ix_learner_mark_lookup", "learner_mark", ["learner_code", "component_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_learner_mark_lookup", table_name="learner_mark")
    op.drop_index(op.f("ix_learner_mark_recorded_at"), table_name="learner_mark")
    op.drop_index(op.f("ix_learner_mark_session_id"), table_name="learner_mark")
    op.drop_index(op.f("ix_learner_mark_component_id"), table_name="learner_mark")
    op.drop_index(op.f("ix_learner_mark_learner_code"), table_name="learner_mark")
    op.drop_table("learner_mark")
    op.drop_column("learner_attempt", "order_observed")
