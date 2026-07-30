"""Reduce the Junyi problem log to the columns Bayesian Knowledge Tracing actually reads.

The published log is 25,925,992 rows and 2.49 GB across seventeen columns, which does not
fit on the development machine. BKT reads five of those columns, so this projects them and
writes Parquet, which is small enough to hold locally and to keep under a checksum.

This module deliberately imports nothing from `kda.platform`: it runs on a machine that has
pandas and pyarrow and nothing else, so the reduction can be executed wherever the source
file happens to live. See ADR-0006.
"""

import hashlib
import json
from dataclasses import asdict, dataclass
from enum import Enum
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

USER_COLUMN = "user_id"
EXERCISE_COLUMN = "exercise"
CORRECT_COLUMN = "correct"
TIME_COLUMN = "time_done"
ATTEMPT_COLUMN = "problem_number"

# The five of seventeen columns BKT reads: who, which component, whether the first attempt
# was right, and two independent ways to order a learner's opportunities.
KEPT_COLUMNS = (USER_COLUMN, EXERCISE_COLUMN, CORRECT_COLUMN, TIME_COLUMN, ATTEMPT_COLUMN)

PARQUET_SCHEMA = pa.schema(
    [
        pa.field(USER_COLUMN, pa.string(), nullable=False),
        pa.field(EXERCISE_COLUMN, pa.string(), nullable=False),
        pa.field(CORRECT_COLUMN, pa.bool_(), nullable=True),
        pa.field(TIME_COLUMN, pa.int64(), nullable=True),
        pa.field(ATTEMPT_COLUMN, pa.int32(), nullable=True),
    ]
)

_TRUE_TOKENS = frozenset({"true", "t", "1", "yes", "y"})
_FALSE_TOKENS = frozenset({"false", "f", "0", "no", "n"})

DEFAULT_CHUNK_ROWS = 1_000_000
_CHECKSUM_CHUNK_BYTES = 1 << 20


class ProblemLogError(Exception):
    """The problem log could not be reduced to a trustworthy BKT input."""


class MalformedProblemLogError(ProblemLogError):
    def __init__(self, detail: str) -> None:
        super().__init__(f"The Junyi problem log could not be parsed: {detail}")
        self.detail = detail


class TimeEncoding(Enum):
    """How `time_done` is written in the source, decided once and applied to every chunk."""

    EPOCH_MICROSECONDS = "epoch_microseconds"
    TIMESTAMP_TEXT = "timestamp_text"


@dataclass(frozen=True, slots=True)
class ReductionReport:
    source: str
    source_sha256: str
    source_bytes: int
    destination: str
    destination_sha256: str
    destination_bytes: int
    rows_read: int
    distinct_users: int
    distinct_exercises: int
    null_correct: int
    null_time: int
    time_encoding: str
    kept_columns: list[str]

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2, sort_keys=True)

    def render(self) -> str:
        shrink = self.source_bytes / self.destination_bytes if self.destination_bytes else 0
        return (
            f"rows={self.rows_read} users={self.distinct_users} "
            f"exercises={self.distinct_exercises} "
            f"bytes {self.source_bytes} -> {self.destination_bytes} ({shrink:.1f}x smaller)"
        )


def reduce_problem_log(
    source: Path,
    destination: Path,
    chunk_rows: int = DEFAULT_CHUNK_ROWS,
) -> ReductionReport:
    """Stream the log, keep KEPT_COLUMNS, and write Parquet. No row is dropped."""
    destination.parent.mkdir(parents=True, exist_ok=True)

    users: set[str] = set()
    exercises: set[str] = set()
    rows_read = 0
    null_correct = 0
    null_time = 0
    encoding: TimeEncoding | None = None

    writer = pq.ParquetWriter(destination, PARQUET_SCHEMA, compression="zstd")
    try:
        for chunk in _read_chunks(source, chunk_rows):
            if encoding is None:
                encoding = _detect_time_encoding(chunk[TIME_COLUMN])

            frame = _normalise(chunk, encoding)
            rows_read += len(frame)
            users.update(frame[USER_COLUMN].unique().tolist())
            exercises.update(frame[EXERCISE_COLUMN].unique().tolist())
            null_correct += int(frame[CORRECT_COLUMN].isna().sum())
            null_time += int(frame[TIME_COLUMN].isna().sum())

            writer.write_table(
                pa.Table.from_pandas(frame, schema=PARQUET_SCHEMA, preserve_index=False)
            )
    finally:
        writer.close()

    if rows_read == 0:
        raise MalformedProblemLogError(f"{source} contained no data rows")

    return ReductionReport(
        source=str(source),
        source_sha256=sha256_of(source),
        source_bytes=source.stat().st_size,
        destination=str(destination),
        destination_sha256=sha256_of(destination),
        destination_bytes=destination.stat().st_size,
        rows_read=rows_read,
        distinct_users=len(users),
        distinct_exercises=len(exercises),
        null_correct=null_correct,
        null_time=null_time,
        time_encoding=encoding.value if encoding else "unknown",
        kept_columns=list(KEPT_COLUMNS),
    )


def _read_chunks(source: Path, chunk_rows: int) -> "pd.io.parsers.TextFileReader":
    try:
        return pd.read_csv(
            source,
            usecols=list(KEPT_COLUMNS),
            dtype=str,
            chunksize=chunk_rows,
            encoding="utf-8-sig",
            on_bad_lines="error",
        )
    except ValueError as exc:
        raise MalformedProblemLogError(
            f"{source} is missing one of the required columns {KEPT_COLUMNS}: {exc}"
        ) from exc


def _detect_time_encoding(column: "pd.Series[str]") -> TimeEncoding:
    sample = column.dropna()
    if sample.empty:
        return TimeEncoding.EPOCH_MICROSECONDS
    if pd.to_numeric(sample.head(1000), errors="coerce").notna().all():
        return TimeEncoding.EPOCH_MICROSECONDS
    return TimeEncoding.TIMESTAMP_TEXT


def _normalise(chunk: pd.DataFrame, encoding: TimeEncoding) -> pd.DataFrame:
    missing_key = chunk[USER_COLUMN].isna() | chunk[EXERCISE_COLUMN].isna()
    if bool(missing_key.any()):
        raise MalformedProblemLogError(
            f"{int(missing_key.sum())} row(s) have no user_id or no exercise; the log cannot be "
            "attributed to a learner or a knowledge component"
        )

    return pd.DataFrame(
        {
            USER_COLUMN: chunk[USER_COLUMN].astype("string"),
            EXERCISE_COLUMN: chunk[EXERCISE_COLUMN].astype("string"),
            CORRECT_COLUMN: _to_boolean(chunk[CORRECT_COLUMN]),
            TIME_COLUMN: _to_epoch_microseconds(chunk[TIME_COLUMN], encoding),
            ATTEMPT_COLUMN: pd.to_numeric(chunk[ATTEMPT_COLUMN], errors="coerce").astype("Int32"),
        }
    )


def _to_boolean(column: "pd.Series[str]") -> "pd.Series[bool]":
    lowered = column.str.strip().str.lower()
    result: pd.Series[bool] = pd.Series(pd.NA, index=column.index, dtype="boolean")
    result[lowered.isin(list(_TRUE_TOKENS))] = True
    result[lowered.isin(list(_FALSE_TOKENS))] = False

    # A value that is neither true nor false nor missing means the column does not mean what
    # this reduction assumes, and every mastery estimate downstream would be built on it.
    unexpected = lowered[lowered.notna() & result.isna()]
    if not unexpected.empty:
        raise MalformedProblemLogError(
            f"{CORRECT_COLUMN} holds values that are neither true nor false, for example "
            f"{sorted(set(unexpected.head(5)))!r}"
        )
    return result


def _to_epoch_microseconds(column: "pd.Series[str]", encoding: TimeEncoding) -> "pd.Series[int]":
    if encoding is TimeEncoding.EPOCH_MICROSECONDS:
        return pd.to_numeric(column, errors="coerce").astype("Int64")
    parsed = pd.to_datetime(column, errors="coerce", utc=True, format="mixed")
    return (parsed.astype("int64") // 1_000).astype("Int64").where(parsed.notna())


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(_CHECKSUM_CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()
