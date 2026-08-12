"""What a result file records about the code and the data that produced it.

Section 3 of the charter requires every evaluation artifact to carry the commit, the seed,
the dataset version and the preprocessing configuration, so that a number quoted in the
thesis can be re-derived or challenged. The seed and the configuration belong to whichever
study is running. The commit and the dataset checksums are the same question whoever is
asking, so they are answered here rather than copied into each runner.

It sits in the package, not beside the scripts in evaluation/, because that is where mypy,
ruff and pytest reach. The runners already put backend/src on the path to import the study
logic; this is one more import along the same road.
"""

import json
import subprocess
from pathlib import Path

# Excluded from the dirtiness check below: a study writes its artifact here as it finishes,
# so by the time a second study starts, the tree carries a file the first one created.
#
# That file is the output of a run, not an input to one. It cannot have changed the
# behaviour of code that has not run yet, so treating it as a modification says something
# false. It is not hypothetical: running the two configurations of study 2 back to back
# stamped the second unreproducible on the strength of the first one's output, with the
# source untouched between them.
RESULTS_PATHSPEC = ":(exclude)evaluation/results/"

UNKNOWN = "unknown"
DIRTY_SUFFIX = "-dirty"


def current_commit(repository: Path) -> str:
    """The commit, marked dirty when the tree carries source changes that commit lacks.

    A bare SHA on a result produced from a modified tree names code that never produced it,
    which is worse than no SHA at all: it looks reproducible and is not. When git cannot
    answer at all the result is marked dirty for the same reason, because a tree nobody
    could verify must not read as a tree someone did.
    """
    head = _git(repository, "rev-parse", "HEAD")
    if head is None:
        return UNKNOWN
    modified = _git(repository, "status", "--porcelain", "--", RESULTS_PATHSPEC)
    if modified is None or modified:
        return f"{head}{DIRTY_SUFFIX}"
    return head


def reproducible(commit: str) -> bool:
    """Whether a recorded commit identifies a tree the run could be repeated from."""
    return commit != UNKNOWN and not commit.endswith(DIRTY_SUFFIX)


def dataset_provenance(reduction_report: Path) -> dict[str, object]:
    """Checksums identifying the reduced problem log the parameters were fitted from.

    Reported as missing rather than omitted, so an artifact written without the report says
    which of its provenance is absent instead of quietly carrying less than it claims.
    """
    if not reduction_report.is_file():
        return {"reduction_report": "missing"}
    report: dict[str, object] = json.loads(reduction_report.read_text(encoding="utf-8"))
    return {
        "name": "junyi_2015_chang",
        "problem_log_sha256": report.get("source_sha256"),
        "reduced_parquet_sha256": report.get("destination_sha256"),
        "rows": report.get("rows_read"),
        "reduced_by_commit": report.get("commit"),
    }


def _git(repository: Path, *arguments: str) -> str | None:
    """None when git is absent or refuses, so callers decide what silence means."""
    try:
        completed = subprocess.run(
            ["git", *arguments],
            capture_output=True,
            text=True,
            check=True,
            cwd=repository,
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None
    return completed.stdout.strip()
