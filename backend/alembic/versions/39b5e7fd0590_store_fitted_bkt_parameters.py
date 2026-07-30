"""store fitted bkt parameters

Revision ID: 39b5e7fd0590
Revises: d7d2801441a3
Create Date: 2026-07-30 16:40:57.190077

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "39b5e7fd0590"
down_revision: str | None = "d7d2801441a3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "bkt_parameters",
        sa.Column("component_id", sa.String(length=128), nullable=False),
        sa.Column("prior", sa.Float(), nullable=False),
        sa.Column("learns", sa.Float(), nullable=False),
        sa.Column("guesses", sa.Float(), nullable=False),
        sa.Column("slips", sa.Float(), nullable=False),
        sa.Column("source", sa.String(length=16), nullable=False),
        sa.Column("students", sa.Integer(), nullable=False),
        sa.Column("opportunities", sa.Integer(), nullable=False),
        sa.CheckConstraint("guesses + slips < 1", name="ck_bkt_not_degenerate"),
        sa.CheckConstraint("guesses BETWEEN 0 AND 1", name="ck_bkt_guesses"),
        sa.CheckConstraint("learns BETWEEN 0 AND 1", name="ck_bkt_learns"),
        sa.CheckConstraint("prior BETWEEN 0 AND 1", name="ck_bkt_prior"),
        sa.CheckConstraint("slips BETWEEN 0 AND 1", name="ck_bkt_slips"),
        sa.PrimaryKeyConstraint("component_id"),
    )


def downgrade() -> None:
    op.drop_table("bkt_parameters")
