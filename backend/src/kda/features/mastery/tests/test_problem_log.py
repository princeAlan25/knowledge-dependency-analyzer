from pathlib import Path

import pandas as pd
import pytest

from kda.features.mastery.problem_log import (
    KEPT_COLUMNS,
    MalformedProblemLogError,
    TimeEncoding,
    reduce_problem_log,
)

ALL_COLUMNS = (
    "user_id,exercise,problem_type,problem_number,topic_mode,suggested,review_mode,"
    "time_done,time_taken,time_taken_attempts,correct,count_attempts,hint_used,"
    "count_hints,hint_time_taken_list,earned_proficiency,points_earned\n"
)


def row(
    user: str,
    exercise: str,
    correct: str,
    time_done: str,
    problem_number: str = "1",
) -> str:
    return (
        f"{user},{exercise},practice,{problem_number},TRUE,FALSE,FALSE,"
        f"{time_done},12,12,{correct},1,FALSE,0,,FALSE,10\n"
    )


def write_log(tmp_path: Path, rows: str) -> Path:
    path = tmp_path / "junyi_ProblemLog_original.csv"
    path.write_text(ALL_COLUMNS + rows, encoding="utf-8")
    return path


def test_keeps_only_the_columns_bkt_reads(tmp_path: Path) -> None:
    source = write_log(
        tmp_path,
        row("u1", "addition_1", "TRUE", "1349978124000000")
        + row("u2", "addition_1", "FALSE", "1349978125000000"),
    )
    destination = tmp_path / "reduced.parquet"
    report = reduce_problem_log(source, destination, chunk_rows=10)

    frame = pd.read_parquet(destination)
    assert tuple(frame.columns) == KEPT_COLUMNS
    assert report.rows_read == 2
    assert report.distinct_users == 2
    assert report.distinct_exercises == 1


def test_no_row_is_dropped(tmp_path: Path) -> None:
    """The reduction is a projection; discarding rows would be an invisible filter."""
    rows = "".join(row(f"u{i}", "addition_1", "TRUE", str(1349978124000000 + i)) for i in range(50))
    source = write_log(tmp_path, rows)
    destination = tmp_path / "reduced.parquet"

    report = reduce_problem_log(source, destination, chunk_rows=7)

    assert report.rows_read == 50
    assert len(pd.read_parquet(destination)) == 50


def test_chunk_size_does_not_change_the_output(tmp_path: Path) -> None:
    rows = "".join(row(f"u{i}", "addition_1", "TRUE", str(1349978124000000 + i)) for i in range(30))
    source = write_log(tmp_path, rows)

    one = tmp_path / "one.parquet"
    many = tmp_path / "many.parquet"
    first = reduce_problem_log(source, one, chunk_rows=1000)
    second = reduce_problem_log(source, many, chunk_rows=3)

    assert first.rows_read == second.rows_read
    pd.testing.assert_frame_equal(pd.read_parquet(one), pd.read_parquet(many))


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("TRUE", True), ("true", True), ("1", True), ("FALSE", False), ("false", False), ("0", False)],
)
def test_correct_accepts_the_usual_boolean_spellings(
    tmp_path: Path, raw: str, expected: bool
) -> None:
    source = write_log(tmp_path, row("u1", "addition_1", raw, "1349978124000000"))
    destination = tmp_path / "reduced.parquet"
    reduce_problem_log(source, destination, chunk_rows=10)

    assert bool(pd.read_parquet(destination)["correct"].iloc[0]) is expected


def test_an_unrecognised_correct_value_is_rejected(tmp_path: Path) -> None:
    """Every mastery estimate rests on this column meaning what the reduction assumes."""
    source = write_log(tmp_path, row("u1", "addition_1", "maybe", "1349978124000000"))
    with pytest.raises(MalformedProblemLogError, match="neither true nor false"):
        reduce_problem_log(source, tmp_path / "reduced.parquet", chunk_rows=10)


def test_numeric_time_is_read_as_epoch_microseconds(tmp_path: Path) -> None:
    source = write_log(tmp_path, row("u1", "addition_1", "TRUE", "1349978124000000"))
    destination = tmp_path / "reduced.parquet"
    report = reduce_problem_log(source, destination, chunk_rows=10)

    assert report.time_encoding == TimeEncoding.EPOCH_MICROSECONDS.value
    assert int(pd.read_parquet(destination)["time_done"].iloc[0]) == 1349978124000000


def test_textual_time_is_converted_to_epoch_microseconds(tmp_path: Path) -> None:
    source = write_log(tmp_path, row("u1", "addition_1", "TRUE", "2012-10-11 17:55:24 UTC"))
    destination = tmp_path / "reduced.parquet"
    report = reduce_problem_log(source, destination, chunk_rows=10)

    assert report.time_encoding == TimeEncoding.TIMESTAMP_TEXT.value
    assert int(pd.read_parquet(destination)["time_done"].iloc[0]) == 1349978124000000


def test_a_row_without_a_user_or_exercise_is_rejected(tmp_path: Path) -> None:
    source = write_log(tmp_path, row("", "addition_1", "TRUE", "1349978124000000"))
    with pytest.raises(MalformedProblemLogError, match="no user_id or no exercise"):
        reduce_problem_log(source, tmp_path / "reduced.parquet", chunk_rows=10)


def test_a_missing_required_column_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "junyi_ProblemLog_original.csv"
    path.write_text("user_id,exercise\nu1,addition_1\n", encoding="utf-8")
    with pytest.raises(MalformedProblemLogError, match="missing one of the required columns"):
        reduce_problem_log(path, tmp_path / "reduced.parquet", chunk_rows=10)


def test_an_empty_log_is_rejected(tmp_path: Path) -> None:
    source = write_log(tmp_path, "")
    with pytest.raises(MalformedProblemLogError, match="no data rows"):
        reduce_problem_log(source, tmp_path / "reduced.parquet", chunk_rows=10)


def test_the_report_identifies_both_files_by_checksum(tmp_path: Path) -> None:
    source = write_log(tmp_path, row("u1", "addition_1", "TRUE", "1349978124000000"))
    report = reduce_problem_log(source, tmp_path / "reduced.parquet", chunk_rows=10)

    assert len(report.source_sha256) == 64
    assert len(report.destination_sha256) == 64
    assert report.source_bytes == source.stat().st_size
    assert "sha256" in report.to_json()
