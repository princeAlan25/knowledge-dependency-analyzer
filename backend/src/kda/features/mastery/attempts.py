"""In-memory access to the reduced attempt log, sliced by knowledge component."""

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from kda.domain import KnowledgeComponentId
from kda.features.mastery.errors import (
    InsufficientOpportunitiesError,
    UnknownKnowledgeComponentError,
)
from kda.features.mastery.problem_log import (
    ATTEMPT_COLUMN,
    CORRECT_COLUMN,
    EXERCISE_COLUMN,
    TIME_COLUMN,
    USER_COLUMN,
)

# The practical floor from the pyBKT literature: enough learners, each with a long enough
# sequence, for the four parameters to be identifiable. Both halves matter, and counting
# students who clear the sequence bar is not the same as the mean sequence length - most
# learners attempt a component a handful of times, which drags any mean below the bar even
# for the busiest components in the dataset.
DEFAULT_MINIMUM_STUDENTS = 50
DEFAULT_MINIMUM_SEQUENCE = 15


@dataclass(frozen=True, slots=True)
class ComponentCoverage:
    component: KnowledgeComponentId
    students: int
    opportunities: int
    qualifying_students: int

    def meets_floor(
        self,
        minimum_students: int = DEFAULT_MINIMUM_STUDENTS,
        minimum_sequence: int = DEFAULT_MINIMUM_SEQUENCE,
    ) -> bool:
        del minimum_sequence  # already applied when qualifying_students was counted
        return self.qualifying_students >= minimum_students


class AttemptLog:
    """The reduced Junyi log, held column-wise so the whole thing fits in memory.

    `user_id` and `exercise` are read back dictionary-encoded, which is what keeps 25.9M
    rows inside a few hundred megabytes rather than several gigabytes of Python strings.
    """

    def __init__(self, table: pa.Table, minimum_sequence: int = DEFAULT_MINIMUM_SEQUENCE) -> None:
        # The log is written a chunk at a time, so each row group carries its own dictionary
        # and an aggregation across them fails with "Unifying differing dictionaries". Merging
        # them once here costs a single pass and makes every later group_by work.
        self._table = table.unify_dictionaries()
        self._minimum_sequence = minimum_sequence
        self._coverage = _measure_coverage(self._table, minimum_sequence)

    @classmethod
    def from_parquet(
        cls, path: Path, minimum_sequence: int = DEFAULT_MINIMUM_SEQUENCE
    ) -> "AttemptLog":
        table = pq.read_table(
            path,
            columns=[USER_COLUMN, EXERCISE_COLUMN, CORRECT_COLUMN, TIME_COLUMN, ATTEMPT_COLUMN],
            read_dictionary=[USER_COLUMN, EXERCISE_COLUMN],
        )
        return cls(table, minimum_sequence)

    def __len__(self) -> int:
        return int(self._table.num_rows)

    @property
    def components(self) -> tuple[KnowledgeComponentId, ...]:
        return tuple(sorted(self._coverage))

    def coverage(self, component: KnowledgeComponentId) -> ComponentCoverage:
        found = self._coverage.get(component)
        if found is None:
            raise UnknownKnowledgeComponentError(component)
        return found

    def all_coverage(self) -> tuple[ComponentCoverage, ...]:
        return tuple(self._coverage[name] for name in self.components)

    def fittable(
        self, minimum_students: int = DEFAULT_MINIMUM_STUDENTS
    ) -> tuple[KnowledgeComponentId, ...]:
        return tuple(
            name
            for name in self.components
            if self._coverage[name].meets_floor(minimum_students, self._minimum_sequence)
        )

    def observations(
        self,
        component: KnowledgeComponentId,
        minimum_students: int = DEFAULT_MINIMUM_STUDENTS,
    ) -> pd.DataFrame:
        """Rows for one component, ordered per student, shaped for pyBKT.

        Raises rather than returning a frame the estimator cannot responsibly fit.
        """
        coverage = self.coverage(component)
        if not coverage.meets_floor(minimum_students, self._minimum_sequence):
            raise InsufficientOpportunitiesError(
                component=component,
                students=coverage.students,
                qualifying_students=coverage.qualifying_students,
                required_students=minimum_students,
                required_sequence=self._minimum_sequence,
            )
        return self.raw_observations(component)

    def raw_observations(self, component: KnowledgeComponentId) -> pd.DataFrame:
        """Rows for one component with no floor applied. Use only where thin data is expected."""
        self.coverage(component)
        selected = self._table.filter(
            pc.equal(self._table.column(EXERCISE_COLUMN), pa.scalar(component))
        )
        frame = selected.to_pandas()
        frame[USER_COLUMN] = frame[USER_COLUMN].astype(str)
        frame[EXERCISE_COLUMN] = frame[EXERCISE_COLUMN].astype(str)
        frame[CORRECT_COLUMN] = frame[CORRECT_COLUMN].astype("int8")
        ordered: pd.DataFrame = frame.sort_values(
            [USER_COLUMN, TIME_COLUMN, ATTEMPT_COLUMN], kind="stable"
        )
        return ordered

    def responses_for(self, student_id: str) -> dict[tuple[str, KnowledgeComponentId], list[bool]]:
        """One learner's outcomes per component, in the order they were recorded.

        Keyed the way `ReplayProbeSource` asks for it, because a probe replays a real attempt
        rather than inventing one: a diagnostic session against real data needs this learner's
        history in exactly this shape. Empty when the log holds nothing for them, which is the
        honest answer rather than an error — plenty of learners are absent from a reduced log.
        """
        selected = self._table.filter(
            pc.equal(self._table.column(USER_COLUMN), pa.scalar(student_id))
        )
        if selected.num_rows == 0:
            return {}

        frame = selected.to_pandas()
        frame[EXERCISE_COLUMN] = frame[EXERCISE_COLUMN].astype(str)
        ordered = frame.sort_values([EXERCISE_COLUMN, TIME_COLUMN, ATTEMPT_COLUMN], kind="stable")

        responses: dict[tuple[str, KnowledgeComponentId], list[bool]] = {}
        for component, rows in ordered.groupby(EXERCISE_COLUMN, sort=True):
            key = (student_id, KnowledgeComponentId(str(component)))
            responses[key] = [bool(value) for value in rows[CORRECT_COLUMN]]
        return responses

    def __iter__(self) -> Iterator[ComponentCoverage]:
        return iter(self.all_coverage())


def _measure_coverage(
    table: pa.Table, minimum_sequence: int
) -> dict[KnowledgeComponentId, ComponentCoverage]:
    per_student = table.group_by([EXERCISE_COLUMN, USER_COLUMN]).aggregate([(USER_COLUMN, "count")])
    sequence_lengths = per_student.column(f"{USER_COLUMN}_count")

    totals = per_student.group_by(EXERCISE_COLUMN).aggregate(
        [(USER_COLUMN, "count"), (f"{USER_COLUMN}_count", "sum")]
    )
    long_enough = (
        per_student.filter(pc.greater_equal(sequence_lengths, minimum_sequence))
        .group_by(EXERCISE_COLUMN)
        .aggregate([(USER_COLUMN, "count")])
    )

    qualifying = dict(
        zip(
            long_enough.column(EXERCISE_COLUMN).to_pylist(),
            long_enough.column(f"{USER_COLUMN}_count").to_pylist(),
            strict=False,
        )
    )

    coverage: dict[KnowledgeComponentId, ComponentCoverage] = {}
    for name, students, opportunities in zip(
        totals.column(EXERCISE_COLUMN).to_pylist(),
        totals.column(f"{USER_COLUMN}_count").to_pylist(),
        totals.column(f"{USER_COLUMN}_count_sum").to_pylist(),
        strict=False,
    ):
        component = KnowledgeComponentId(name)
        coverage[component] = ComponentCoverage(
            component=component,
            students=int(students),
            opportunities=int(opportunities),
            qualifying_students=int(qualifying.get(name, 0)),
        )
    return coverage
