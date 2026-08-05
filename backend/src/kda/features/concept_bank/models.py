from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from kda.platform.database import Base


class ConceptBankEntryRow(Base):
    """One learner's confirmed standing at one knowledge component.

    This is the learner's durable record, not a cache. It answers two questions: what does
    this person demonstrably know, and what should their prior be when they return. A cache
    could be discarded; this cannot, which is why it carries the evidence behind each entry
    rather than only the number.
    """

    __tablename__ = "concept_bank_entry"
    __table_args__ = (
        CheckConstraint("posterior BETWEEN 0 AND 1", name="ck_bank_posterior"),
        CheckConstraint("probes_served >= 0", name="ck_bank_probes"),
    )

    student_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    component_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_component.id", ondelete="CASCADE"), primary_key=True
    )
    posterior: Mapped[float] = mapped_column(Float)
    mastered: Mapped[bool] = mapped_column()
    probes_served: Mapped[int] = mapped_column(Integer)
    # Which kind of parameters produced this, so a verdict resting on pooled parameters is
    # never mistaken later for one resting on a fitted estimate.
    evidence: Mapped[str] = mapped_column(String(16))
    confirmed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class LearnerAssessmentRow(Base):
    """One observation of one learner at one component, kept forever.

    `concept_bank_entry` above answers "where does this learner stand now", and upserts, so it
    holds one row per component no matter how many sessions produced it. That is the right
    shape for seeding priors and the wrong shape for answering "how did they get here" - a
    question a teacher asks constantly and the entry table cannot answer at all, because each
    session overwrites the last.

    This table is append-only. Every assessment adds a row carrying the prior it started from
    and the posterior it reached, so a learner's history is recoverable in the order it
    happened rather than inferred from a single timestamp.

    Kept separate rather than versioning the entry table: the entry is read on every trace to
    seed priors and wants exactly one row per component, while this is read only when someone
    asks for a history and grows without bound. Different lifetimes, different access
    patterns, different tables.
    """

    __tablename__ = "learner_assessment"
    __table_args__ = (
        CheckConstraint("prior BETWEEN 0 AND 1", name="ck_assessment_prior"),
        CheckConstraint("posterior BETWEEN 0 AND 1", name="ck_assessment_posterior"),
        CheckConstraint("probes_served >= 0", name="ck_assessment_probes"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[str] = mapped_column(String(64), index=True)
    component_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_component.id", ondelete="CASCADE"), index=True
    )
    # Where the posterior started this session, which is what makes movement visible: a
    # session that changed nothing looks identical to one that never happened without it.
    prior: Mapped[float] = mapped_column(Float)
    posterior: Mapped[float] = mapped_column(Float)
    mastered: Mapped[bool] = mapped_column()
    probes_served: Mapped[int] = mapped_column(Integer)
    evidence: Mapped[str] = mapped_column(String(16))
    # Groups the components assessed in one sitting, so a journey reads as sessions rather
    # than as a flat list of observations.
    session_id: Mapped[str] = mapped_column(String(64), index=True)
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
