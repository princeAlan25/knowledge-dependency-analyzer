"""Tables for a candidate curriculum and the expert review of it.

Deliberately self-contained. A CBC concept is not a `knowledge_component`: those rows are
Junyi exercises with attempt data behind them, and a concept read out of a syllabus has none
of that and may never acquire any. Pointing these tables at that one would assert a
correspondence nobody has established and would make the review depend on ingestion having
run.

Removed edges are stored beside kept ones under a `kept` flag rather than being discarded.
The lecturer is judging what the model proposed, so what refinement cut - and why - has to
remain visible to them and to anyone auditing the result afterwards.
"""

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from kda.platform.database import Base


class CurriculumSubDomainRow(Base):
    """One sub-domain under study, and the syllabus section it came from."""

    __tablename__ = "curriculum_sub_domain"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    # The citation, not a filename. A result has to be traceable to the document behind it.
    source: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CurriculumConceptRow(Base):
    __tablename__ = "curriculum_concept"

    sub_domain_id: Mapped[str] = mapped_column(
        ForeignKey("curriculum_sub_domain.id", ondelete="CASCADE"), primary_key=True
    )
    concept_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    # The name as written in the syllabus, before normalisation flattened it to an identifier.
    # The lecturer reads this; the pipeline uses the id.
    display_name: Mapped[str] = mapped_column(String(256))


class CurriculumCandidateEdgeRow(Base):
    """One proposal, with everything needed to judge or audit it.

    The provenance columns are not metadata. The claim being tested is about what a model
    proposed, so a proposal whose model, prompt and raw answer cannot be named is not evidence,
    and an expert's verdict on it means nothing without knowing what they were shown.
    """

    __tablename__ = "curriculum_candidate_edge"
    __table_args__ = (
        CheckConstraint("confidence BETWEEN 0 AND 1", name="ck_candidate_confidence"),
        CheckConstraint("prerequisite_id <> dependent_id", name="ck_candidate_not_self"),
        # The review screen reads kept and removed edges separately on every load.
        Index("ix_candidate_edge_kept", "sub_domain_id", "kept"),
        ForeignKeyConstraint(
            ["sub_domain_id", "prerequisite_id"],
            ["curriculum_concept.sub_domain_id", "curriculum_concept.concept_id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["sub_domain_id", "dependent_id"],
            ["curriculum_concept.sub_domain_id", "curriculum_concept.concept_id"],
            ondelete="CASCADE",
        ),
    )

    sub_domain_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    prerequisite_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    dependent_id: Mapped[str] = mapped_column(String(128), primary_key=True)

    relation: Mapped[str] = mapped_column(String(16))
    confidence: Mapped[float] = mapped_column(Float)

    # False for an edge refinement removed. Kept rather than deleted so the review screen can
    # show what was cut and why.
    kept: Mapped[bool] = mapped_column()
    removal_reason: Mapped[str | None] = mapped_column(String(32), default=None)
    removal_detail: Mapped[str | None] = mapped_column(Text, default=None)

    model: Mapped[str] = mapped_column(String(128))
    prompt_version: Mapped[str] = mapped_column(String(64))
    temperature: Mapped[float] = mapped_column(Float)
    raw_response: Mapped[str] = mapped_column(Text)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class CurriculumEdgeReviewRow(Base):
    """One expert's verdict on one candidate edge.

    Keyed by reviewer as well as edge, so two lecturers judging the same edge produce two rows
    and inter-rater agreement has something to compare. A verdict is never overwritten by
    another reviewer's.
    """

    __tablename__ = "curriculum_edge_review"
    __table_args__ = (
        CheckConstraint("verdict IN ('accept', 'reject', 'reverse')", name="ck_review_verdict"),
    )

    sub_domain_id: Mapped[str] = mapped_column(
        ForeignKey("curriculum_sub_domain.id", ondelete="CASCADE"), primary_key=True
    )
    reviewer: Mapped[str] = mapped_column(String(64), primary_key=True)
    prerequisite_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    dependent_id: Mapped[str] = mapped_column(String(128), primary_key=True)

    verdict: Mapped[str] = mapped_column(String(16))
    note: Mapped[str] = mapped_column(Text, default="")
    reviewed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
