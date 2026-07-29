from pathlib import Path

import pytest

from kda.domain import KnowledgeComponentId
from kda.features.knowledge_graph import (
    DuplicateKnowledgeComponentError,
    MalformedExerciseTableError,
    PrerequisiteGraph,
    UnknownPrerequisiteError,
    build_graph,
    read_exercise_table,
)

HEADER = (
    "name,live,prerequisites,h_position,v_position,creation_date,"
    "seconds_per_fast_problem,pretty_display_name,short_display_name,topic,area\n"
)


def write_table(tmp_path: Path, rows: str, header: str = HEADER) -> Path:
    path = tmp_path / "junyi_Exercise_table.csv"
    path.write_text(header + rows, encoding="utf-8")
    return path


def test_reads_names_prerequisites_and_taxonomy(tmp_path: Path) -> None:
    path = write_table(
        tmp_path,
        "counting_out_1_20_objects,1,,0,0,2012-01-01,10,Counting,Count,counting,arithmetic\n"
        "addition_1,1,counting_out_1_20_objects,1,0,2012-01-01,12,Addition,Add,addition,arithmetic\n",
    )
    table = read_exercise_table(path)

    assert table.component_ids == (
        KnowledgeComponentId("counting_out_1_20_objects"),
        KnowledgeComponentId("addition_1"),
    )
    assert table.exercises[0].prerequisites == ()
    assert table.exercises[1].prerequisites == (KnowledgeComponentId("counting_out_1_20_objects"),)
    assert table.exercises[1].topic == "addition"
    assert table.exercises[1].area == "arithmetic"


def test_underscores_inside_a_name_are_not_treated_as_a_separator(tmp_path: Path) -> None:
    path = write_table(
        tmp_path,
        "multiplication_0.5,1,,0,0,2012-01-01,10,Mult,M,multiplication,arithmetic\n"
        "multiplication_1,1,multiplication_0.5,1,0,2012-01-01,10,Mult1,M1,multiplication,arithmetic\n",
    )
    table = read_exercise_table(path)
    assert table.exercises[1].prerequisites == (KnowledgeComponentId("multiplication_0.5"),)


def test_multiple_prerequisites_are_split_on_commas(tmp_path: Path) -> None:
    path = write_table(
        tmp_path,
        "a,1,,0,0,2012-01-01,10,A,A,t,ar\n"
        "b,1,,0,0,2012-01-01,10,B,B,t,ar\n"
        'c,1,"a,b",0,0,2012-01-01,10,C,C,t,ar\n',
    )
    table = read_exercise_table(path)
    assert table.exercises[2].prerequisites == (
        KnowledgeComponentId("a"),
        KnowledgeComponentId("b"),
    )
    assert len(table.edges()) == 2


def test_a_repeated_prerequisite_produces_one_edge(tmp_path: Path) -> None:
    path = write_table(
        tmp_path,
        'a,1,,0,0,2012-01-01,10,A,A,t,ar\nb,1,"a,a",0,0,2012-01-01,10,B,B,t,ar\n',
    )
    assert len(read_exercise_table(path).edges()) == 1


@pytest.mark.parametrize("marker", ["", "null", "NULL", "None", "nan", "   "])
def test_missing_prerequisite_markers_yield_no_edges(tmp_path: Path, marker: str) -> None:
    path = write_table(tmp_path, f"a,1,{marker},0,0,2012-01-01,10,A,A,t,ar\n")
    table = read_exercise_table(path)
    assert table.exercises[0].prerequisites == ()


def test_identical_repeated_rows_are_collapsed(tmp_path: Path) -> None:
    """The published table repeats two retired exercises verbatim apart from creation_date."""
    path = write_table(
        tmp_path,
        "a,1,,0,0,2014-06-20,10,A,A,t,ar\na,1,,0,0,2014-04-30,10,A,A,t,ar\n",
    )
    table = read_exercise_table(path)
    assert table.component_ids == (KnowledgeComponentId("a"),)


def test_repeated_rows_that_disagree_are_rejected(tmp_path: Path) -> None:
    path = write_table(
        tmp_path,
        "p,1,,0,0,2012-01-01,10,P,P,t,ar\n"
        "a,1,,0,0,2012-01-01,10,A,A,t,ar\n"
        "a,1,p,0,0,2012-01-01,10,A,A,t,ar\n",
    )
    with pytest.raises(DuplicateKnowledgeComponentError, match="differing"):
        read_exercise_table(path)


@pytest.mark.parametrize("marker", ["N/A", "n/a"])
def test_na_topic_and_area_become_missing(tmp_path: Path, marker: str) -> None:
    path = write_table(tmp_path, f"a,1,,0,0,2012-01-01,10,A,A,{marker},{marker}\n")
    exercise = read_exercise_table(path).exercises[0]
    assert exercise.topic is None
    assert exercise.area is None


def test_a_missing_required_column_is_rejected(tmp_path: Path) -> None:
    path = write_table(tmp_path, "a,1\n", header="name,live\n")
    with pytest.raises(MalformedExerciseTableError, match="prerequisites"):
        read_exercise_table(path)


def test_an_empty_file_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "empty.csv"
    path.write_text("", encoding="utf-8")
    with pytest.raises(MalformedExerciseTableError, match="empty"):
        read_exercise_table(path)


def test_a_utf8_bom_does_not_corrupt_the_first_column(tmp_path: Path) -> None:
    path = tmp_path / "bom.csv"
    path.write_text(HEADER + "a,1,,0,0,2012-01-01,10,A,A,t,ar\n", encoding="utf-8-sig")
    assert read_exercise_table(path).component_ids == (KnowledgeComponentId("a"),)


def test_a_prerequisite_that_is_not_an_exercise_is_rejected(tmp_path: Path) -> None:
    path = write_table(tmp_path, "a,1,ghost,0,0,2012-01-01,10,A,A,t,ar\n")
    table = read_exercise_table(path)
    with pytest.raises(UnknownPrerequisiteError) as caught:
        PrerequisiteGraph(components=table.component_ids, edges=table.edges())
    assert caught.value.missing == KnowledgeComponentId("ghost")


def test_build_graph_reports_a_stable_checksum(tmp_path: Path) -> None:
    rows = "a,1,,0,0,2012-01-01,10,A,A,t,ar\nb,1,a,0,0,2012-01-01,10,B,B,t,ar\n"
    first, first_report = build_graph(write_table(tmp_path / "one", rows))
    second, second_report = build_graph(write_table(tmp_path / "two", rows))

    assert first_report.source_sha256 == second_report.source_sha256
    assert len(first_report.source_sha256) == 64
    assert first.statistics() == second.statistics()


@pytest.fixture(autouse=True)
def _make_subdirectories(tmp_path: Path) -> None:
    (tmp_path / "one").mkdir(exist_ok=True)
    (tmp_path / "two").mkdir(exist_ok=True)
