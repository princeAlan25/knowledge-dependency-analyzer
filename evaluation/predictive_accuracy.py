"""Study 1: held-out predictive accuracy of the BKT estimator on Junyi.

Re-runnable from a clean checkout given the reduced problem log and its report. Writes a
timestamped artifact to evaluation/results/ recording the metric, the commit, the seed, the
dataset checksum and the preprocessing configuration, as section 3 of the charter requires.

    uv run --project backend python evaluation/predictive_accuracy.py

Fitting every component takes tens of minutes. --components caps the number scored, for a
quick check that the pipeline runs; a capped run is marked partial in its artifact and must
not be quoted as a result.
"""

import argparse
import json
import subprocess
import sys
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPOSITORY / "backend" / "src"))

from kda.features.mastery.attempts import (  # noqa: E402
    DEFAULT_MINIMUM_SEQUENCE,
    DEFAULT_MINIMUM_STUDENTS,
    AttemptLog,
)
from kda.features.mastery.evaluation import DEFAULT_HELDOUT_FRACTION, evaluate  # noqa: E402

DATA = REPOSITORY / "backend" / "data" / "raw"
PARQUET = DATA / "junyi_problem_log.parquet"
REDUCTION_REPORT = DATA / "junyi_problem_log.report.json"
RESULTS = REPOSITORY / "evaluation" / "results"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=20260801)
    parser.add_argument("--heldout-fraction", type=float, default=DEFAULT_HELDOUT_FRACTION)
    parser.add_argument("--minimum-students", type=int, default=DEFAULT_MINIMUM_STUDENTS)
    parser.add_argument("--minimum-sequence", type=int, default=DEFAULT_MINIMUM_SEQUENCE)
    parser.add_argument("--num-fits", type=int, default=5)
    parser.add_argument(
        "--components",
        type=int,
        default=None,
        help="score only the first N components; marks the artifact partial",
    )
    arguments = parser.parse_args(argv)

    if not PARQUET.is_file():
        sys.stderr.write(f"{PARQUET} is missing. See docs/runbooks/reduce-problem-log.md.\n")
        return 2

    log = AttemptLog.from_parquet(PARQUET, minimum_sequence=arguments.minimum_sequence)
    fittable = log.fittable(arguments.minimum_students)
    targets = fittable[: arguments.components] if arguments.components else fittable
    partial = arguments.components is not None and len(targets) < len(fittable)

    started = datetime.now(UTC)
    result = evaluate(
        log,
        seed=arguments.seed,
        components=targets,
        heldout_fraction=arguments.heldout_fraction,
        minimum_students=arguments.minimum_students,
        num_fits=arguments.num_fits,
    )
    finished = datetime.now(UTC)

    artifact = {
        "study": "predictive_accuracy",
        "partial": partial,
        "started_utc": started.isoformat(),
        "finished_utc": finished.isoformat(),
        "duration_seconds": round((finished - started).total_seconds(), 1),
        "commit": _current_commit(),
        "seed": arguments.seed,
        "dataset": _dataset_provenance(),
        "preprocessing": {
            "heldout_fraction": arguments.heldout_fraction,
            "split_unit": "student",
            "minimum_students": arguments.minimum_students,
            "minimum_sequence": arguments.minimum_sequence,
            "num_fits": arguments.num_fits,
            "components_in_log": len(log.components),
            "components_fittable": len(fittable),
            "components_targeted": len(targets),
        },
        "metrics": {
            # The headline figure. Averaging per-component AUCs measures discrimination
            # within a component, which is what BKT claims to provide.
            "weighted_component_auc": result.weighted_component_auc,
            "mean_component_auc": result.mean_component_auc,
            "median_component_auc": result.median_component_auc,
            # Reported for comparability with papers that pool every prediction, and
            # inflated relative to the above because component base rates differ so widely
            # that telling components apart is itself predictive. Not the headline.
            "pooled_auc": result.pooled_auc,
            "rmse": result.rmse,
            "predictions": result.predictions,
            "components_scored": result.components_scored,
            "components_skipped": result.components_skipped,
        },
        "per_component": [
            {**asdict(score), "parameters": _render(score)} for score in result.per_component
        ],
    }

    RESULTS.mkdir(parents=True, exist_ok=True)
    stamp = started.strftime("%Y%m%dT%H%M%SZ")
    destination = RESULTS / f"predictive_accuracy_{stamp}.json"
    destination.write_text(json.dumps(artifact, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    sys.stdout.write(f"{result.render()}\n")
    if partial:
        sys.stdout.write("PARTIAL RUN - not a reportable result\n")
    sys.stdout.write(f"artifact {destination}\n")
    return 0


def _render(score: object) -> dict[str, float]:
    parameters = score.parameters  # type: ignore[attr-defined]
    return {
        "prior": parameters.prior.value,
        "learns": parameters.learns.value,
        "guesses": parameters.guesses.value,
        "slips": parameters.slips.value,
    }


def _dataset_provenance() -> dict[str, object]:
    if not REDUCTION_REPORT.is_file():
        return {"reduction_report": "missing"}
    report = json.loads(REDUCTION_REPORT.read_text(encoding="utf-8"))
    return {
        "name": "junyi_2015_chang",
        "problem_log_sha256": report.get("source_sha256"),
        "reduced_parquet_sha256": report.get("destination_sha256"),
        "rows": report.get("rows_read"),
        "reduced_by_commit": report.get("commit"),
    }


def _current_commit() -> str:
    """The commit, marked dirty when the tree carries changes that commit does not contain.

    A bare SHA on a result produced from a modified working tree names code that never
    produced it, which is worse than no SHA at all: it looks reproducible and is not.
    """
    head = _git("rev-parse", "HEAD")
    if head is None:
        return "unknown"
    modified = _git("status", "--porcelain")
    return f"{head}-dirty" if modified else head


def _git(*arguments: str) -> str | None:
    try:
        completed = subprocess.run(
            ["git", *arguments],
            capture_output=True,
            text=True,
            check=True,
            cwd=REPOSITORY,
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None
    return completed.stdout.strip()


if __name__ == "__main__":
    sys.exit(main())
