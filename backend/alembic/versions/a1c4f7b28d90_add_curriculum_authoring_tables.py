"""add curriculum authoring tables

Revision ID: a1c4f7b28d90
Revises: edc29892e551
Create Date: 2026-08-02 18:40:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a1c4f7b28d90"
down_revision: str | None = "edc29892e551"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "curriculum_sub_domain",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "curriculum_concept",
        sa.Column("sub_domain_id", sa.String(length=64), nullable=False),
        sa.Column("concept_id", sa.String(length=128), nullable=False),
        sa.Column("display_name", sa.String(length=256), nullable=False),
        sa.ForeignKeyConstraint(
            ["sub_domain_id"], ["curriculum_sub_domain.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("sub_domain_id", "concept_id"),
    )

    op.create_table(
        "curriculum_candidate_edge",
        sa.Column("sub_domain_id", sa.String(length=64), nullable=False),
        sa.Column("prerequisite_id", sa.String(length=128), nullable=False),
        sa.Column("dependent_id", sa.String(length=128), nullable=False),
        sa.Column("relation", sa.String(length=16), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("kept", sa.Boolean(), nullable=False),
        sa.Column("removal_reason", sa.String(length=32), nullable=True),
        sa.Column("removal_detail", sa.Text(), nullable=True),
        sa.Column("model", sa.String(length=128), nullable=False),
        sa.Column("prompt_version", sa.String(length=64), nullable=False),
        sa.Column("temperature", sa.Float(), nullable=False),
        sa.Column("raw_response", sa.Text(), nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("confidence BETWEEN 0 AND 1", name="ck_candidate_confidence"),
        sa.CheckConstraint("prerequisite_id <> dependent_id", name="ck_candidate_not_self"),
        sa.ForeignKeyConstraint(
            ["sub_domain_id", "prerequisite_id"],
            ["curriculum_concept.sub_domain_id", "curriculum_concept.concept_id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["sub_domain_id", "dependent_id"],
            ["curriculum_concept.sub_domain_id", "curriculum_concept.concept_id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("sub_domain_id", "prerequisite_id", "dependent_id"),
    )
    op.create_index(
        "ix_candidate_edge_kept",
        "curriculum_candidate_edge",
        ["sub_domain_id", "kept"],
    )

    op.create_table(
        "curriculum_edge_review",
        sa.Column("sub_domain_id", sa.String(length=64), nullable=False),
        sa.Column("reviewer", sa.String(length=64), nullable=False),
        sa.Column("prerequisite_id", sa.String(length=128), nullable=False),
        sa.Column("dependent_id", sa.String(length=128), nullable=False),
        sa.Column("verdict", sa.String(length=16), nullable=False),
        sa.Column("note", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "reviewed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("verdict IN ('accept', 'reject', 'reverse')", name="ck_review_verdict"),
        sa.ForeignKeyConstraint(
            ["sub_domain_id"], ["curriculum_sub_domain.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("sub_domain_id", "reviewer", "prerequisite_id", "dependent_id"),
    )


def downgrade() -> None:
    op.drop_table("curriculum_edge_review")
    op.drop_index("ix_candidate_edge_kept", table_name="curriculum_candidate_edge")
    op.drop_table("curriculum_candidate_edge")
    op.drop_table("curriculum_concept")
    op.drop_table("curriculum_sub_domain")
