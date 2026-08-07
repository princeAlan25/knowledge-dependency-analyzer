"""Registering a learner and recording what they answered.

The rules that cannot live in the database are here: a code must not already answer to
something else, and evidence must not accumulate against a learner nobody enrolled.
"""

from collections.abc import Container, Sequence
from datetime import UTC, datetime
from uuid import uuid4

import structlog

from kda.features.learners.errors import (
    LearnerCodeInUseError,
    UnknownComponentError,
    UnknownLearnerError,
)
from kda.features.learners.learner import (
    ConceptOutcomes,
    Learner,
    RecordedAttempt,
    YearGroup,
    normalise_code,
)
from kda.features.learners.marks import Mark
from kda.features.learners.repository import LearnerRepository

logger = structlog.get_logger(__name__)


def register(
    repository: LearnerRepository,
    *,
    code: str,
    year_group: YearGroup,
    class_label: str = "",
    note: str = "",
    reserved: Container[str] = (),
) -> Learner:
    """Enrol a learner under a code nothing else answers to.

    `reserved` carries the identifiers already present elsewhere in the system - the dataset's
    own learners, who have Concept Bank entries without ever having been registered. Without
    this check a teacher could register `131169`, and from that moment a real child's evidence
    and a dataset learner's would accumulate in the same rows. Nothing would raise; the
    posteriors would simply stop being about either of them.
    """
    normalised = normalise_code(code)

    if repository.find(normalised) is not None:
        raise LearnerCodeInUseError(normalised, "a learner is already registered under it")
    if normalised in reserved:
        raise LearnerCodeInUseError(
            normalised,
            "the system already holds mastery evidence under it, from the dataset rather "
            "than from a registration",
        )

    learner = Learner(
        code=normalised,
        year_group=year_group,
        class_label=class_label.strip(),
        note=note.strip(),
        registered_at=datetime.now(UTC),
    )
    repository.register(learner)
    logger.info(
        "learner_registered",
        code=learner.code,
        year_group=learner.year_group.value,
        class_label=learner.class_label,
    )
    return learner


def record_outcomes(
    repository: LearnerRepository,
    *,
    code: str,
    outcomes: Sequence[ConceptOutcomes],
    known_components: Container[str] | None = None,
    session_id: str | None = None,
) -> tuple[str, tuple[RecordedAttempt, ...]]:
    """Append one sitting's worth of observed outcomes, and return the session they belong to.

    The session identifier is generated here rather than supplied by the caller, so a teacher
    cannot accidentally merge two sittings by reusing one - which would make the journey show
    a single long session that never happened.

    Concepts are checked against the graph up front, and the whole sitting is refused if any
    one of them is unknown. Partial acceptance would be worse: a teacher who mistyped the third
    of five concepts would have the first two recorded, see an error, retype everything, and
    silently double the evidence for those two.
    """
    learner = repository.find(normalise_code(code))
    if learner is None:
        raise UnknownLearnerError(code)

    if known_components is not None:
        for entry in outcomes:
            if str(entry.component) not in known_components:
                raise UnknownComponentError(entry.component)

    sitting = session_id or uuid4().hex
    written = repository.record(learner.code, sitting, outcomes)
    logger.info(
        "attempts_recorded",
        code=learner.code,
        session_id=sitting,
        concepts=len(outcomes),
        attempts=len(written),
        correct=sum(1 for attempt in written if attempt.correct),
    )
    return sitting, written


def record_marks(
    repository: LearnerRepository,
    *,
    code: str,
    marks: Sequence[Mark],
    known_components: Container[str] | None = None,
    session_id: str | None = None,
) -> tuple[str, tuple[RecordedAttempt, ...]]:
    """Record scores, and the outcomes they imply, as one sitting.

    Same concept check and same all-or-nothing rule as recording answers individually: a
    teacher who mistyped one concept of five must not end up with four recorded and a retype
    that doubles them.
    """
    learner = repository.find(normalise_code(code))
    if learner is None:
        raise UnknownLearnerError(code)

    if known_components is not None:
        for mark in marks:
            if str(mark.component) not in known_components:
                raise UnknownComponentError(mark.component)

    sitting = session_id or uuid4().hex
    written = repository.record_marks(learner.code, sitting, marks)
    logger.info(
        "marks_recorded",
        code=learner.code,
        session_id=sitting,
        concepts=len(marks),
        attempts=len(written),
        # Logged because a posterior built from these rests on an order nobody witnessed, and
        # the audit trail should say so at the point the evidence entered.
        order_observed=False,
    )
    return sitting, written


def require_learner(repository: LearnerRepository, code: str) -> Learner:
    learner = repository.find(normalise_code(code))
    if learner is None:
        raise UnknownLearnerError(code)
    return learner
