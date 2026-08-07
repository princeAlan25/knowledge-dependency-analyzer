"""The rules that cannot live in the database.

A fake repository rather than a real one: these are decisions the service makes, and running
them against Postgres would test SQLAlchemy instead.
"""

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime

import pytest

from kda.domain import KnowledgeComponentId
from kda.features.learners.errors import (
    EmptyAttemptSequenceError,
    InvalidLearnerCodeError,
    LearnerCodeInUseError,
    UnknownComponentError,
    UnknownLearnerError,
)
from kda.features.learners.learner import (
    ConceptOutcomes,
    Learner,
    RecordedAttempt,
    RecordedMark,
    YearGroup,
    normalise_code,
)
from kda.features.learners.marks import Mark, expand
from kda.features.learners.service import record_outcomes, register, require_learner


class FakeRepository:
    def __init__(self) -> None:
        self.learners: dict[str, Learner] = {}
        self.attempts: list[RecordedAttempt] = []
        self.marks: list[RecordedMark] = []

    def register(self, learner: Learner) -> None:
        self.learners[learner.code] = learner

    def find(self, code: str) -> Learner | None:
        return self.learners.get(code)

    def all_learners(self) -> tuple[Learner, ...]:
        return tuple(self.learners[code] for code in sorted(self.learners))

    def record(
        self, code: str, session_id: str, outcomes: Sequence[ConceptOutcomes]
    ) -> tuple[RecordedAttempt, ...]:
        written: list[RecordedAttempt] = []
        for entry in outcomes:
            already = sum(1 for a in self.attempts if a.component == entry.component)
            for offset, correct in enumerate(entry.outcomes):
                attempt = RecordedAttempt(
                    component=entry.component,
                    ordinal=already + offset,
                    correct=correct,
                    session_id=session_id,
                    recorded_at=datetime.now(UTC),
                )
                self.attempts.append(attempt)
                written.append(attempt)
        return tuple(written)

    def record_marks(
        self, code: str, session_id: str, marks: Sequence[Mark]
    ) -> tuple[RecordedAttempt, ...]:
        written: list[RecordedAttempt] = []
        for mark in marks:
            self.marks.append(
                RecordedMark(
                    component=mark.component,
                    score=mark.score,
                    out_of=mark.out_of,
                    session_id=session_id,
                    recorded_at=datetime.now(UTC),
                )
            )
            already = sum(1 for a in self.attempts if a.component == mark.component)
            for offset, correct in enumerate(expand(mark)):
                attempt = RecordedAttempt(
                    component=mark.component,
                    ordinal=already + offset,
                    correct=correct,
                    session_id=session_id,
                    recorded_at=datetime.now(UTC),
                )
                self.attempts.append(attempt)
                written.append(attempt)
        return tuple(written)

    def marks_for(self, code: str) -> tuple[RecordedMark, ...]:
        del code
        return tuple(self.marks)

    def attempts_for(self, code: str) -> tuple[RecordedAttempt, ...]:
        del code
        return tuple(self.attempts)

    def responses_for(self, code: str) -> Mapping[tuple[str, KnowledgeComponentId], Sequence[bool]]:
        responses: dict[tuple[str, KnowledgeComponentId], list[bool]] = {}
        for attempt in self.attempts:
            responses.setdefault((code, attempt.component), []).append(attempt.correct)
        return responses


def kc(name: str) -> KnowledgeComponentId:
    return KnowledgeComponentId(name)


def enrol(repository: FakeRepository, code: str = "RP-S1-001") -> Learner:
    return register(repository, code=code, year_group=YearGroup.S1, class_label="1A")


class TestRegistration:
    def test_registers_a_learner_with_no_personal_data(self) -> None:
        repository = FakeRepository()

        learner = enrol(repository)

        assert learner.code == "RP-S1-001"
        assert learner.year_group is YearGroup.S1
        assert learner.class_label == "1A"
        # The record carries nothing that identifies a person. If a name field is ever added,
        # this is the test that should stop it without a deliberate decision.
        assert set(vars(Learner)["__slots__"]) == {
            "code",
            "year_group",
            "class_label",
            "note",
            "registered_at",
        }

    def test_trims_surrounding_whitespace_from_the_code(self) -> None:
        repository = FakeRepository()

        learner = register(repository, code="  RP-S1-002  ", year_group=YearGroup.S2)

        assert learner.code == "RP-S1-002"

    def test_rejects_a_blank_code(self) -> None:
        with pytest.raises(InvalidLearnerCodeError):
            register(FakeRepository(), code="   ", year_group=YearGroup.S1)

    def test_rejects_a_code_containing_a_space(self) -> None:
        """A stray space is invisible on screen and produces a second learner."""
        with pytest.raises(InvalidLearnerCodeError, match="cannot contain spaces"):
            register(FakeRepository(), code="RP S1 003", year_group=YearGroup.S1)

    def test_rejects_a_code_longer_than_the_student_id_columns_hold(self) -> None:
        with pytest.raises(InvalidLearnerCodeError, match="64 characters"):
            register(FakeRepository(), code="x" * 65, year_group=YearGroup.S1)

    def test_rejects_a_code_already_registered(self) -> None:
        repository = FakeRepository()
        enrol(repository)

        with pytest.raises(LearnerCodeInUseError, match="already registered"):
            enrol(repository)

    def test_rejects_a_code_the_dataset_already_answers_to(self) -> None:
        """The collision that would merge a real child's record with a dataset learner's.

        Junyi learners hold Concept Bank entries without ever having been registered. Nothing
        would raise if a teacher registered over one; the posteriors would simply stop being
        about either of them.
        """
        with pytest.raises(LearnerCodeInUseError, match="from the dataset"):
            register(
                FakeRepository(),
                code="131169",
                year_group=YearGroup.S1,
                reserved=frozenset({"131169", "52505"}),
            )

    def test_case_is_significant_because_a_register_may_distinguish_it(self) -> None:
        repository = FakeRepository()
        register(repository, code="rp-s1-004", year_group=YearGroup.S1)

        register(repository, code="RP-S1-004", year_group=YearGroup.S1)

        assert len(repository.all_learners()) == 2


class TestRecordingOutcomes:
    def test_records_what_the_learner_answered_in_order(self) -> None:
        repository = FakeRepository()
        enrol(repository)

        _, written = record_outcomes(
            repository,
            code="RP-S1-001",
            outcomes=[ConceptOutcomes(component=kc("adding_fractions"), outcomes=[True, False])],
        )

        assert [attempt.correct for attempt in written] == [True, False]
        assert [attempt.ordinal for attempt in written] == [0, 1]

    def test_ordinals_continue_across_sittings_rather_than_restarting(self) -> None:
        """The guard against counting one outcome twice.

        The diagnostic replays attempts in order and skips those earlier sessions consumed. If
        a second sitting restarted at zero, the skip would land on the wrong attempts and
        evidence would be reused - the arithmetic stays correct while its inputs stop being
        independent, which tightens the posterior on evidence that never existed.
        """
        repository = FakeRepository()
        enrol(repository)
        component = kc("adding_fractions")

        record_outcomes(
            repository,
            code="RP-S1-001",
            outcomes=[ConceptOutcomes(component=component, outcomes=[True, False])],
        )
        _, second = record_outcomes(
            repository,
            code="RP-S1-001",
            outcomes=[ConceptOutcomes(component=component, outcomes=[True])],
        )

        assert [attempt.ordinal for attempt in second] == [2]

    def test_each_sitting_gets_its_own_session_identifier(self) -> None:
        repository = FakeRepository()
        enrol(repository)
        outcomes = [ConceptOutcomes(component=kc("adding_fractions"), outcomes=[True])]

        first, _ = record_outcomes(repository, code="RP-S1-001", outcomes=outcomes)
        second, _ = record_outcomes(repository, code="RP-S1-001", outcomes=outcomes)

        assert first != second

    def test_refuses_to_record_against_a_learner_nobody_enrolled(self) -> None:
        with pytest.raises(UnknownLearnerError):
            record_outcomes(
                FakeRepository(),
                code="RP-S1-999",
                outcomes=[ConceptOutcomes(component=kc("adding_fractions"), outcomes=[True])],
            )

    def test_refuses_a_concept_the_graph_does_not_contain(self) -> None:
        repository = FakeRepository()
        enrol(repository)

        with pytest.raises(UnknownComponentError, match="invented_concept"):
            record_outcomes(
                repository,
                code="RP-S1-001",
                outcomes=[ConceptOutcomes(component=kc("invented_concept"), outcomes=[True])],
                known_components=frozenset({"adding_fractions"}),
            )

    def test_refuses_the_whole_sitting_when_one_concept_is_unknown(self) -> None:
        """Partial acceptance would double the evidence for whichever concepts landed."""
        repository = FakeRepository()
        enrol(repository)

        with pytest.raises(UnknownComponentError):
            record_outcomes(
                repository,
                code="RP-S1-001",
                outcomes=[
                    ConceptOutcomes(component=kc("adding_fractions"), outcomes=[True]),
                    ConceptOutcomes(component=kc("invented_concept"), outcomes=[False]),
                ],
                known_components=frozenset({"adding_fractions"}),
            )

        assert repository.attempts == []

    def test_refuses_a_concept_recorded_with_no_outcomes(self) -> None:
        """Otherwise the journey shows a sitting that happened and observed nothing."""
        with pytest.raises(EmptyAttemptSequenceError):
            ConceptOutcomes(component=kc("adding_fractions"), outcomes=[])

    def test_responses_come_back_in_the_shape_the_diagnostic_replays_from(self) -> None:
        """Keyed by (learner, concept), which is what ReplayProbeSource expects.

        A learner whose evidence a teacher typed in is then indistinguishable to everything
        downstream from one whose evidence came from the problem log, and there is no second
        code path to keep in step.
        """
        repository = FakeRepository()
        enrol(repository)
        record_outcomes(
            repository,
            code="RP-S1-001",
            outcomes=[
                ConceptOutcomes(component=kc("adding_fractions"), outcomes=[True, False, True])
            ],
        )

        responses = repository.responses_for("RP-S1-001")

        assert responses[("RP-S1-001", kc("adding_fractions"))] == [True, False, True]


class TestLookup:
    def test_require_learner_names_the_missing_code(self) -> None:
        with pytest.raises(UnknownLearnerError, match="RP-S1-404"):
            require_learner(FakeRepository(), "RP-S1-404")

    def test_require_learner_normalises_before_looking_up(self) -> None:
        repository = FakeRepository()
        enrol(repository)

        assert require_learner(repository, "  RP-S1-001 ").code == "RP-S1-001"


def test_normalise_code_is_the_single_place_a_code_is_cleaned() -> None:
    assert normalise_code("  RP-S1-001\t") == "RP-S1-001"
