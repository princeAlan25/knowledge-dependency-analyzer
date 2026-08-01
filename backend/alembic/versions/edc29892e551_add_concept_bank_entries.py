"""add concept bank entries

Revision ID: edc29892e551
Revises: 39b5e7fd0590
Create Date: 2026-08-01 16:03:24.955597

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "edc29892e551"
down_revision: str | None = "39b5e7fd0590"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "concept_bank_entry",
        sa.Column("student_id", sa.String(length=64), nullable=False),
        sa.Column("component_id", sa.String(length=128), nullable=False),
        sa.Column("posterior", sa.Float(), nullable=False),
        sa.Column("mastered", sa.Boolean(), nullable=False),
        sa.Column("probes_served", sa.Integer(), nullable=False),
        sa.Column("evidence", sa.String(length=16), nullable=False),
        sa.Column(
            "confirmed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("posterior BETWEEN 0 AND 1", name="ck_bank_posterior"),
        sa.CheckConstraint("probes_served >= 0", name="ck_bank_probes"),
        sa.ForeignKeyConstraint(["component_id"], ["knowledge_component.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("student_id", "component_id"),
    )


def downgrade() -> None:
    op.drop_table("concept_bank_entry")
