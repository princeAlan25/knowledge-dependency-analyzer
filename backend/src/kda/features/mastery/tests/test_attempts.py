import pyarrow as pa
import pytest

from kda.domain import KnowledgeComponentId
from kda.features.mastery.attempts import AttemptLog
from kda.features.mastery.errors import (
    InsufficientOpportunitiesError,
    UnknownKnowledgeComponentError,
)

AttemptRow = tuple[str, str, bool, int, int]


def build_log(rows: list[AttemptRow], minimum_sequence: int = 3) -> AttemptLog:
    table = pa.table(
        {
            "user_id": pa.array([r[0] for r in rows], pa.string()).dictionary_encode(),
            "exercise": pa.array([r[1] for r in rows], pa.string()).dictionary_encode(),
            "correct": pa.array([r[2] for r in rows], pa.bool_()),
            "time_done": pa.array([r[3] for r in rows], pa.int64()),
            "problem_number": pa.array([r[4] for r in rows], pa.int32()),
        }
    )
    return AttemptLog(table, minimum_sequence=minimum_sequence)


def attempts(user: str, exercise: str, count: int, start: int = 0) -> list[AttemptRow]:
    return [(user, exercise, i % 2 == 0, start + i, i + 1) for i in range(count)]


def test_one_learners_responses_come_back_keyed_for_the_probe_source() -> None:
    log = build_log(attempts("u1", "addition_1", 3) + attempts("u2", "addition_1", 3, start=100))

    responses = log.responses_for("u1")

    assert list(responses) == [("u1", KnowledgeComponentId("addition_1"))]
    assert responses[("u1", KnowledgeComponentId("addition_1"))] == [True, False, True]


def test_a_learners_responses_are_split_by_component() -> None:
    log = build_log(attempts("u1", "addition_1", 2) + attempts("u1", "subtraction_1", 3, start=50))

    responses = log.responses_for("u1")

    assert sorted(component for _, component in responses) == ["addition_1", "subtraction_1"]
    assert len(responses[("u1", KnowledgeComponentId("subtraction_1"))]) == 3


def test_responses_keep_the_order_they_were_recorded_in() -> None:
    """A probe replays the next real attempt, so the sequence has to survive intact."""
    rows = [
        ("u1", "addition_1", True, 300, 3),
        ("u1", "addition_1", False, 100, 1),
        ("u1", "addition_1", False, 200, 2),
    ]
    log = build_log(rows)

    assert log.responses_for("u1")[("u1", KnowledgeComponentId("addition_1"))] == [
        False,
        False,
        True,
    ]


def test_a_learner_absent_from_the_log_yields_nothing_rather_than_an_error() -> None:
    log = build_log(attempts("u1", "addition_1", 3))

    assert log.responses_for("nobody") == {}


def test_coverage_counts_students_opportunities_and_qualifiers() -> None:
    log = build_log(
        attempts("u1", "addition_1", 5) + attempts("u2", "addition_1", 2, start=100),
        minimum_sequence=3,
    )
    coverage = log.coverage(KnowledgeComponentId("addition_1"))

    assert coverage.students == 2
    assert coverage.opportunities == 7
    # Only u1 reaches three opportunities.
    assert coverage.qualifying_students == 1


def test_a_component_absent_from_the_log_is_reported() -> None:
    log = build_log(attempts("u1", "addition_1", 5))
    with pytest.raises(UnknownKnowledgeComponentError):
        log.coverage(KnowledgeComponentId("nowhere"))


def test_thin_components_are_refused_rather_than_fitted() -> None:
    log = build_log(attempts("u1", "addition_1", 5), minimum_sequence=3)
    with pytest.raises(InsufficientOpportunitiesError) as caught:
        log.observations(KnowledgeComponentId("addition_1"), minimum_students=50)

    error = caught.value
    assert error.qualifying_students == 1
    assert error.required_students == 50
    assert error.required_sequence == 3


def test_observations_are_returned_once_the_floor_is_met() -> None:
    rows: list[AttemptRow] = []
    for index in range(4):
        rows += attempts(f"u{index}", "addition_1", 5, start=index * 100)
    log = build_log(rows, minimum_sequence=3)

    frame = log.observations(KnowledgeComponentId("addition_1"), minimum_students=4)

    assert len(frame) == 20
    assert set(frame["exercise"]) == {"addition_1"}
    assert frame["correct"].dtype.name == "int8"


def test_observations_are_ordered_within_each_student() -> None:
    rows = [
        ("u1", "addition_1", True, 300, 3),
        ("u1", "addition_1", False, 100, 1),
        ("u1", "addition_1", True, 200, 2),
    ]
    log = build_log(rows, minimum_sequence=1)
    frame = log.raw_observations(KnowledgeComponentId("addition_1"))

    assert list(frame["time_done"]) == [100, 200, 300]


def test_fittable_lists_only_components_clearing_the_floor() -> None:
    rows: list[AttemptRow] = []
    for index in range(3):
        rows += attempts(f"u{index}", "busy", 5, start=index * 100)
    rows += attempts("solo", "quiet", 5, start=999)
    log = build_log(rows, minimum_sequence=3)

    assert log.fittable(minimum_students=3) == (KnowledgeComponentId("busy"),)
    assert set(log.components) == {KnowledgeComponentId("busy"), KnowledgeComponentId("quiet")}


def test_raw_observations_bypass_the_floor() -> None:
    log = build_log(attempts("u1", "addition_1", 2), minimum_sequence=3)
    assert len(log.raw_observations(KnowledgeComponentId("addition_1"))) == 2


def test_a_table_whose_chunks_hold_different_dictionaries_is_handled() -> None:
    """The real log is written chunk by chunk, so each row group encodes its own dictionary.

    Aggregating across them raises "Unifying differing dictionaries" unless they are merged
    first. A single-chunk fixture never reproduces it, which is why this builds two.
    """
    first = pa.table(
        {
            "user_id": pa.array(["u1", "u1", "u1"], pa.string()).dictionary_encode(),
            "exercise": pa.array(["a", "a", "a"], pa.string()).dictionary_encode(),
            "correct": pa.array([True, False, True], pa.bool_()),
            "time_done": pa.array([1, 2, 3], pa.int64()),
            "problem_number": pa.array([1, 2, 3], pa.int32()),
        }
    )
    second = pa.table(
        {
            "user_id": pa.array(["u2", "u2", "u2"], pa.string()).dictionary_encode(),
            "exercise": pa.array(["b", "b", "b"], pa.string()).dictionary_encode(),
            "correct": pa.array([True, True, False], pa.bool_()),
            "time_done": pa.array([4, 5, 6], pa.int64()),
            "problem_number": pa.array([1, 2, 3], pa.int32()),
        }
    )
    combined = pa.concat_tables([first, second])
    assert combined.column("exercise").num_chunks == 2

    log = AttemptLog(combined, minimum_sequence=3)

    assert set(log.components) == {KnowledgeComponentId("a"), KnowledgeComponentId("b")}
    assert log.coverage(KnowledgeComponentId("a")).qualifying_students == 1
    assert len(log.raw_observations(KnowledgeComponentId("b"))) == 3
