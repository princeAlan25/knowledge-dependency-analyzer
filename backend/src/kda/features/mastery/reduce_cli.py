"""Command line entry point for the problem-log reduction, used from Colab.

Kept separate from the rest of the slice's imports so it can run in an environment that has
pandas and pyarrow but not SQLAlchemy, pydantic or pyBKT.
"""

import argparse
import subprocess
import sys
from pathlib import Path

from kda.features.mastery.problem_log import (
    DEFAULT_CHUNK_ROWS,
    ProblemLogError,
    ReductionReport,
    reduce_problem_log,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m kda.features.mastery.reduce_cli",
        description=(
            "Project the Junyi problem log onto the columns BKT reads and write Parquet, "
            "recording the checksum of both files."
        ),
    )
    parser.add_argument("source", type=Path, help="path to junyi_ProblemLog_original.csv")
    parser.add_argument("destination", type=Path, help="path to write the Parquet file")
    parser.add_argument(
        "--chunk-rows",
        type=int,
        default=DEFAULT_CHUNK_ROWS,
        help=f"rows held in memory at once (default {DEFAULT_CHUNK_ROWS})",
    )
    arguments = parser.parse_args(argv)

    source: Path = arguments.source
    if not source.is_file():
        sys.stderr.write(f"problem log not found: {source}\n")
        return 2

    try:
        report = reduce_problem_log(source, arguments.destination, arguments.chunk_rows)
    except ProblemLogError as error:
        sys.stderr.write(f"{type(error).__name__}: {error}\n")
        return 1

    artifact = arguments.destination.with_suffix(".report.json")
    artifact.write_text(_with_commit(report), encoding="utf-8")

    sys.stdout.write(f"{report.render()}\n")
    sys.stdout.write(f"source sha256      {report.source_sha256}\n")
    sys.stdout.write(f"destination sha256 {report.destination_sha256}\n")
    sys.stdout.write(f"report             {artifact}\n")
    return 0


def _with_commit(report: ReductionReport) -> str:
    """The artifact names the commit that produced it, per section 3 of the charter."""
    import json

    payload = json.loads(report.to_json())
    payload["commit"] = _current_commit()
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def _current_commit() -> str:
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
            cwd=Path(__file__).resolve().parent,
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "unknown"
    return completed.stdout.strip()


if __name__ == "__main__":
    sys.exit(main())
