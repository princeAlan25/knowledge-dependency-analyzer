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
