from sqlalchemy import CheckConstraint, Float, String
from sqlalchemy.orm import Mapped, mapped_column

from kda.platform.database import Base


class BktParameterRow(Base):
    """Fitted parameters for one knowledge component.

    Fitting all 527 fittable components takes the better part of an hour, so the result is
    stored rather than recomputed. `source` distinguishes a fit from parameters pooled for a
    component the data could not support, because the trace has to be able to say which kind
    of evidence a verdict rests on.
    """

    __tablename__ = "bkt_parameters"
    __table_args__ = (
        CheckConstraint("prior BETWEEN 0 AND 1", name="ck_bkt_prior"),
        CheckConstraint("learns BETWEEN 0 AND 1", name="ck_bkt_learns"),
        CheckConstraint("guesses BETWEEN 0 AND 1", name="ck_bkt_guesses"),
        CheckConstraint("slips BETWEEN 0 AND 1", name="ck_bkt_slips"),
        # Past this bound the model inverts and a correct answer disproves mastery; see
        # ADR-0007. The estimator refuses such a fit, and the database refuses to hold one.
        CheckConstraint("guesses + slips < 1", name="ck_bkt_not_degenerate"),
    )

    component_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    prior: Mapped[float] = mapped_column(Float)
    learns: Mapped[float] = mapped_column(Float)
    guesses: Mapped[float] = mapped_column(Float)
    slips: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(16))
    students: Mapped[int] = mapped_column()
    opportunities: Mapped[int] = mapped_column()
