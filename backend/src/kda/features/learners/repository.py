"""Persistence for the learner register and the attempts recorded against it.

Behind a Protocol, like every other repository here, so the service can be tested without a
database and so the storage can change without the service noticing.
"""

from collections.abc import Mapping, Sequence
from typing import Protocol

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from kda.domain import KnowledgeComponentId
from kda.features.learners.learner import (
    ConceptOutcomes,
    Learner,
    RecordedAttempt,
    RecordedMark,
    YearGroup,
    next_ordinals,
)
from kda.features.learners.marks import Mark, expand
from kda.features.learners.models import LearnerMarkRow, LearnerRow, RecordedAttemptRow


class LearnerRepository(Protocol):
    def register(self, learner: Learner) -> None: ...

    def find(self, code: str) -> Learner | None: ...

    def all_learners(self) -> tuple[Learner, ...]: ...

    def record(
        self, code: str, session_id: str, outcomes: Sequence[ConceptOutcomes]
    ) -> tuple[RecordedAttempt, ...]: ...

    def record_marks(
        self, code: str, session_id: str, marks: Sequence[Mark]
    ) -> tuple[RecordedAttempt, ...]: ...

    def marks_for(self, code: str) -> tuple[RecordedMark, ...]: ...

    def attempts_for(self, code: str) -> tuple[RecordedAttempt, ...]: ...

    def responses_for(
        self, code: str
    ) -> Mapping[tuple[str, KnowledgeComponentId], Sequence[bool]]: ...


class SqlAlchemyLearnerRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def register(self, learner: Learner) -> None:
        self._session.add(
            LearnerRow(
                code=learner.code,
                year_group=learner.year_group.value,
                class_label=learner.class_label,
                note=learner.note,
                registered_at=learner.registered_at,
            )
        )
        self._session.flush()

    def find(self, code: str) -> Learner | None:
        row = self._session.get(LearnerRow, code)
        return None if row is None else _learner(row)

    def all_learners(self) -> tuple[Learner, ...]:
        rows = self._session.execute(select(LearnerRow).order_by(LearnerRow.code)).scalars()
        return tuple(_learner(row) for row in rows)

    def record(
        self, code: str, session_id: str, outcomes: Sequence[ConceptOutcomes]
    ) -> tuple[RecordedAttempt, ...]:
        """Append outcomes, continuing each concept's ordinal sequence from where it stood.

        The count is read per concept immediately before writing rather than passed in by the
        caller, so two teachers recording for the same learner cannot both start from the same
        ordinal. The unique constraint is the backstop if they race anyway.
        """
        written: list[RecordedAttemptRow] = []
        for entry in outcomes:
            already = self._recorded_count(code, entry.component)
            for ordinal, correct in next_ordinals(already, entry.outcomes):
                row = RecordedAttemptRow(
                    learner_code=code,
                    component_id=str(entry.component),
                    ordinal=ordinal,
                    correct=correct,
                    session_id=session_id,
                )
                self._session.add(row)
                written.append(row)
        self._session.flush()
        return tuple(_attempt(row) for row in written)

    def record_marks(
        self, code: str, session_id: str, marks: Sequence[Mark]
    ) -> tuple[RecordedAttempt, ...]:
        """Keep the mark as written, and append the outcomes it implies.

        Both, deliberately. The attempts are what BKT reads; the mark is what the teacher
        observed, and is the only form that can be shown back to them unchanged. They are
        written in one transaction so a mark can never exist without its evidence, or the
        reverse.
        """
        written: list[RecordedAttemptRow] = []
        for mark in marks:
            self._session.add(
                LearnerMarkRow(
                    learner_code=code,
                    component_id=str(mark.component),
                    score=mark.score,
                    out_of=mark.out_of,
                    session_id=session_id,
                )
            )
            already = self._recorded_count(code, mark.component)
            for offset, correct in enumerate(expand(mark)):
                row = RecordedAttemptRow(
                    learner_code=code,
                    component_id=str(mark.component),
                    ordinal=already + offset,
                    correct=correct,
                    session_id=session_id,
                    # The order was inferred, not seen. Recorded so nothing downstream can
                    # mistake this sequence for one a teacher actually witnessed.
                    order_observed=False,
                )
                self._session.add(row)
                written.append(row)
        self._session.flush()
        return tuple(_attempt(row) for row in written)

    def marks_for(self, code: str) -> tuple[RecordedMark, ...]:
        rows = self._session.execute(
            select(LearnerMarkRow)
            .where(LearnerMarkRow.learner_code == code)
            .order_by(LearnerMarkRow.recorded_at, LearnerMarkRow.id)
        ).scalars()
        return tuple(
            RecordedMark(
                component=KnowledgeComponentId(row.component_id),
                score=row.score,
                out_of=row.out_of,
                session_id=row.session_id,
                recorded_at=row.recorded_at,
            )
            for row in rows
        )

    def attempts_for(self, code: str) -> tuple[RecordedAttempt, ...]:
        rows = self._session.execute(
            select(RecordedAttemptRow)
            .where(RecordedAttemptRow.learner_code == code)
            .order_by(
                RecordedAttemptRow.component_id,
                RecordedAttemptRow.ordinal,
            )
        ).scalars()
        return tuple(_attempt(row) for row in rows)

    def responses_for(self, code: str) -> Mapping[tuple[str, KnowledgeComponentId], Sequence[bool]]:
        """The shape the diagnostic replays from: outcomes per concept, in recorded order.

        Keyed by (learner, concept) because that is what `ReplayProbeSource` expects, which is
        the same source the dataset-backed sessions use. A learner whose evidence a teacher
        typed in and one whose evidence came from the problem log are then indistinguishable
        to everything downstream, and no second code path exists to keep in step.
        """
        responses: dict[tuple[str, KnowledgeComponentId], list[bool]] = {}
        for attempt in self.attempts_for(code):
            responses.setdefault((code, attempt.component), []).append(attempt.correct)
        return responses

    def _recorded_count(self, code: str, component: KnowledgeComponentId) -> int:
        found = self._session.execute(
            select(func.count())
            .select_from(RecordedAttemptRow)
            .where(
                RecordedAttemptRow.learner_code == code,
                RecordedAttemptRow.component_id == str(component),
            )
        ).scalar_one()
        return int(found)


def _learner(row: LearnerRow) -> Learner:
    return Learner(
        code=row.code,
        year_group=YearGroup(row.year_group),
        class_label=row.class_label,
        note=row.note,
        registered_at=row.registered_at,
    )


def _attempt(row: RecordedAttemptRow) -> RecordedAttempt:
    return RecordedAttempt(
        component=KnowledgeComponentId(row.component_id),
        ordinal=row.ordinal,
        correct=row.correct,
        session_id=row.session_id,
        recorded_at=row.recorded_at,
    )
