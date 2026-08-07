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
    # False when this outcome was derived from a mark rather than witnessed in sequence. BKT
    # weighs later answers more heavily, so a mark of 5/10 is consistent with a posterior
    # anywhere from 0.18 to 0.98 depending on an order nobody recorded. Storing the
    # distinction means a derived sequence can never later be mistaken for a witnessed one.
    order_observed: Mapped[bool] = mapped_column(default=True)
    # Groups everything recorded in one sitting, matching the session_id the assessment log
    # uses, so a teacher's data-entry session and the diagnosis it produced line up.
    session_id: Mapped[str] = mapped_column(String(64), index=True)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )


class LearnerMarkRow(Base):
    """A score out of a total, as a teacher wrote it down.

    Kept as well as the attempts derived from it, not instead. The attempts are what BKT reads;
    this is what the teacher actually observed, and it is the only form in which the mark can be
    shown back to them unchanged. Deriving the mark back out of the attempts would be lossy in
    the one direction that matters: 7 of 10 and 14 of 20 expand differently but read the same.

    Append-only, like the attempts. A corrected mark is a new row.
    """

    __tablename__ = "learner_mark"
    __table_args__ = (
        CheckConstraint("out_of BETWEEN 1 AND 100", name="ck_mark_out_of"),
        CheckConstraint("score BETWEEN 0 AND out_of", name="ck_mark_score"),
        Index("ix_learner_mark_lookup", "learner_code", "component_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    learner_code: Mapped[str] = mapped_column(
        ForeignKey("learner.code", ondelete="CASCADE"), index=True
    )
    component_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_component.id", ondelete="CASCADE"), index=True
    )
    score: Mapped[int] = mapped_column(Integer)
    out_of: Mapped[int] = mapped_column(Integer)
    session_id: Mapped[str] = mapped_column(String(64), index=True)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
