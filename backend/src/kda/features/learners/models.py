from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from kda.platform.database import Base


class LearnerRow(Base):
    """One enrolled learner.

    The code is the primary key rather than a surrogate id, because it is what the Concept
    Bank and the assessment log already key on. A surrogate would mean every one of those
    tables needed a join to answer "who is this", and the two identifiers could drift.

    There is no name column, and that is the point. Nothing here identifies a person: the
    teacher holds the mapping from code to child in their own register, and the system holds
    only what it needs to compute with. See the module docstring in `learner.py`.
    """

    __tablename__ = "learner"
    __table_args__ = (
        CheckConstraint("length(code) > 0", name="ck_learner_code_present"),
        CheckConstraint("year_group IN ('S1', 'S2', 'S3')", name="ck_learner_year_group"),
    )

    code: Mapped[str] = mapped_column(String(64), primary_key=True)
    year_group: Mapped[str] = mapped_column(String(8))
    # Free text rather than a foreign key to a class table. There is no class table, because
    # nothing in this system computes over classes - it is a label a teacher reads.
    class_label: Mapped[str] = mapped_column(String(32), default="")
    note: Mapped[str] = mapped_column(String(500), default="")
    registered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class RecordedAttemptRow(Base):
    """One observed outcome, as a teacher recorded it.

    This is the bottom of the evidence stack. `concept_bank_entry` says where a learner stands
    and `learner_assessment` says how they got there, but both are derived; this table is the
    only thing in the system a human puts in directly, and every posterior anywhere is
    computed from it.

    Append-only. A correction is a new attempt, not an edit, because a record that could be
    revised after a posterior was computed from it would make that posterior unreproducible.

    The unique constraint on (learner, component, ordinal) is what keeps the replay honest. The
    diagnostic serves a learner's attempts in order and skips the ones earlier sessions already
    consumed; a duplicate ordinal would let one outcome be counted twice, and the posterior
    would tighten on evidence that never existed.
    """

    __tablename__ = "learner_attempt"
    __table_args__ = (
        UniqueConstraint(
            "learner_code", "component_id", "ordinal", name="uq_learner_attempt_ordinal"
        ),
        CheckConstraint("ordinal >= 0", name="ck_attempt_ordinal"),
        Index("ix_learner_attempt_lookup", "learner_code", "component_id", "ordinal"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    learner_code: Mapped[str] = mapped_column(
        ForeignKey("learner.code", ondelete="CASCADE"), index=True
    )
    component_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_component.id", ondelete="CASCADE"), index=True
    )
    # Position in this learner's sequence at this concept, from zero, continuing across
    # sessions. See RecordedAttempt in learner.py for why it must not restart.
    ordinal: Mapped[int] = mapped_column(Integer)
    correct: Mapped[bool] = mapped_column()
    # Groups everything recorded in one sitting, matching the session_id the assessment log
    # uses, so a teacher's data-entry session and the diagnosis it produced line up.
    session_id: Mapped[str] = mapped_column(String(64), index=True)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
