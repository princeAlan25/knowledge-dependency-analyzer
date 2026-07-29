"""create knowledge component and prerequisite edge tables

Revision ID: d7d2801441a3
Revises:
Create Date: 2026-07-29 09:55:14.935502

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d7d2801441a3"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "knowledge_component",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("topic", sa.String(length=128), nullable=True),
        sa.Column("area", sa.String(length=128), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "prerequisite_edge",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("prerequisite_id", sa.String(length=128), nullable=False),
        sa.Column("dependent_id", sa.String(length=128), nullable=False),
        sa.ForeignKeyConstraint(["dependent_id"], ["knowledge_component.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["prerequisite_id"], ["knowledge_component.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("prerequisite_id", "dependent_id", name="uq_prerequisite_edge"),
    )
    op.create_index(
        op.f("ix_prerequisite_edge_dependent_id"),
        "prerequisite_edge",
        ["dependent_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_prerequisite_edge_prerequisite_id"),
        "prerequisite_edge",
        ["prerequisite_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_prerequisite_edge_prerequisite_id"), table_name="prerequisite_edge")
    op.drop_index(op.f("ix_prerequisite_edge_dependent_id"), table_name="prerequisite_edge")
    op.drop_table("prerequisite_edge")
    op.drop_table("knowledge_component")
