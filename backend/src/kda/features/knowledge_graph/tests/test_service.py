from collections.abc import Iterable
from pathlib import Path

import pytest

from kda.features.knowledge_graph import (
    CyclicPrerequisiteError,
    JunyiExercise,
    PrerequisiteEdge,
    ingest_exercise_table,
)

HEADER = (
    "name,live,prerequisites,h_position,v_position,creation_date,"
    "seconds_per_fast_problem,pretty_display_name,short_display_name,topic,area\n"
)


class RecordingRepository:
    """Stands in for the database so the service can be tested without one."""

    def __init__(self) -> None:
        self.exercises: list[tuple[JunyiExercise, ...]] = []
        self.edges: list[tuple[PrerequisiteEdge, ...]] = []

    def replace_all(
        self,
        exercises: Iterable[JunyiExercise],
        edges: Iterable[PrerequisiteEdge],
    ) -> None:
        self.exercises.append(tuple(exercises))
        self.edges.append(tuple(edges))

    def component_count(self) -> int:
        return len(self.exercises[-1]) if self.exercises else 0

    def edge_count(self) -> int:
        return len(self.edges[-1]) if self.edges else 0


def write_table(tmp_path: Path, rows: str) -> Path:
    path = tmp_path / "junyi_Exercise_table.csv"
    path.write_text(HEADER + rows, encoding="utf-8")
    return path


def test_ingestion_persists_and_reports(tmp_path: Path) -> None:
    path = write_table(
        tmp_path,
        "a,1,,0,0,2012-01-01,10,A,A,t,ar\n"
        "b,1,a,0,0,2012-01-01,10,B,B,t,ar\n"
        "c,1,b,0,0,2012-01-01,10,C,C,t,ar\n",
    )
    repository = RecordingRepository()
    report = ingest_exercise_table(path, repository)

    assert report.statistics.component_count == 3
    assert report.statistics.edge_count == 2
    assert report.statistics.max_depth == 2
    assert report.excluded_edges == ()
    assert repository.component_count() == 3
    assert repository.edge_count() == 2


def test_nothing_is_written_when_the_graph_is_cyclic(tmp_path: Path) -> None:
    path = write_table(
        tmp_path,
        "a,1,b,0,0,2012-01-01,10,A,A,t,ar\nb,1,a,0,0,2012-01-01,10,B,B,t,ar\n",
    )
    repository = RecordingRepository()

    with pytest.raises(CyclicPrerequisiteError):
        ingest_exercise_table(path, repository)

    assert repository.exercises == []


def test_re_running_replaces_rather_than_appends(tmp_path: Path) -> None:
    path = write_table(tmp_path, "a,1,,0,0,2012-01-01,10,A,A,t,ar\n")
    repository = RecordingRepository()

    ingest_exercise_table(path, repository)
    ingest_exercise_table(path, repository)

    assert len(repository.exercises) == 2
    assert repository.component_count() == 1


def test_a_self_prerequisite_is_excluded_rather_than_rejected(tmp_path: Path) -> None:
    """The published table contains two of these; they are data errors, not cycles to break."""
    path = write_table(
        tmp_path,
        "a,1,a,0,0,2012-01-01,10,A,A,t,ar\nb,1,a,0,0,2012-01-01,10,B,B,t,ar\n",
    )
    repository = RecordingRepository()
    report = ingest_exercise_table(path, repository)

    assert len(report.excluded_edges) == 1
    excluded = report.excluded_edges[0]
    assert excluded.edge == PrerequisiteEdge(prerequisite="a", dependent="a")  # type: ignore[arg-type]
    assert "own prerequisite" in excluded.reason
    assert report.statistics.edge_count == 1
    assert repository.edge_count() == 1


def test_excluded_edges_are_not_persisted(tmp_path: Path) -> None:
    path = write_table(tmp_path, "a,1,a,0,0,2012-01-01,10,A,A,t,ar\n")
    repository = RecordingRepository()
    ingest_exercise_table(path, repository)

    assert repository.edges[-1] == ()
    assert repository.component_count() == 1
