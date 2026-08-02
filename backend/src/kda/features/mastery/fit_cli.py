"""Fit every fittable component once and store the result.

    uv run --project backend python -m kda.features.mastery.fit_cli

Takes the better part of an hour over the full graph. Components the data cannot support are
stored with pooled parameters and marked as such, so the tracer has an entry for every
component in the graph and can always say which kind of evidence a verdict rests on.

Each fit is appended to a checkpoint file as it completes, and a re-run resumes from it. An
earlier run reached 341 of 527 components over about an hour, was killed with the process, and
lost all of them, because the parameters lived only in memory until a single write at the end.

The checkpoint is a sidecar file rather than incremental writes to the database on purpose.
`replace_all` is all-or-nothing by design: writing partial results as they arrived would leave
the tracer serving an incomplete parameter set for the length of the run. The checkpoint makes
the expensive computation resumable while the database still moves in one step.

Resuming carries a risk the checkpoint guards against: silently mixing fits produced under
different settings would corrupt a result with no outward sign. The file therefore opens with
the configuration it was produced under, and a run whose settings differ refuses to resume.
"""

import argparse
import json
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import TextIO

import structlog

from kda.domain import KnowledgeComponentId, Probability
from kda.features.knowledge_graph import build_graph
from kda.features.mastery.attempts import DEFAULT_MINIMUM_STUDENTS, AttemptLog
from kda.features.mastery.errors import MasteryError
from kda.features.mastery.estimator import fit_component
from kda.features.mastery.posterior import BktParameters
from kda.features.mastery.repository import (
    FITTED,
    POOLED,
    SqlAlchemyMasteryParameterRepository,
    StoredParameters,
    pool_parameters,
)
from kda.platform.config import get_settings
from kda.platform.database import session_scope

logger = structlog.get_logger(__name__)

DEFAULT_PARQUET = Path("data/raw/junyi_problem_log.parquet")
DEFAULT_CHECKPOINT = Path("data/raw/fit_checkpoint.jsonl")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parquet", type=Path, default=DEFAULT_PARQUET)
    parser.add_argument("--exercise-table", type=Path, default=None)
    parser.add_argument("--minimum-students", type=int, default=DEFAULT_MINIMUM_STUDENTS)
    parser.add_argument("--num-fits", type=int, default=5)
    parser.add_argument("--limit", type=int, default=None, help="fit only the first N")
    parser.add_argument("--checkpoint", type=Path, default=DEFAULT_CHECKPOINT)
    parser.add_argument(
        "--restart",
        action="store_true",
        help="discard any existing checkpoint and fit every component again",
    )
    arguments = parser.parse_args(argv)

    if not arguments.parquet.is_file():
        sys.stderr.write(f"{arguments.parquet} is missing. See docs/runbooks/.\n")
        return 2

    seed = get_settings().random_seed
    log = AttemptLog.from_parquet(arguments.parquet)
    targets = log.fittable(arguments.minimum_students)
    if arguments.limit:
        targets = targets[: arguments.limit]

    fingerprint = _fingerprint(
        parquet=arguments.parquet,
        minimum_students=arguments.minimum_students,
        num_fits=arguments.num_fits,
        seed=seed,
    )
    if arguments.restart:
        arguments.checkpoint.unlink(missing_ok=True)

    try:
        fitted = _resume(arguments.checkpoint, fingerprint)
    except CheckpointMismatchError as error:
        sys.stderr.write(f"{error}\nPass --restart to discard it and fit from scratch.\n")
        return 2

    if fitted:
        logger.info("fit_resumed", from_checkpoint=len(fitted), of=len(targets))

    started = time.monotonic()
    with _checkpoint_writer(arguments.checkpoint, fingerprint) as checkpoint:
        for index, component in enumerate(targets, start=1):
            if component in fitted:
                continue
            try:
                parameters = fit_component(
                    log,
                    component,
                    seed=seed,
                    num_fits=arguments.num_fits,
                    minimum_students=arguments.minimum_students,
                )
            except MasteryError as error:
                logger.warning("fit_failed", component=component, reason=type(error).__name__)
                continue

            fitted[component] = parameters
            _append(checkpoint, component, parameters)
            if index % 25 == 0:
                logger.info("fit_progress", done=index, of=len(targets), fitted=len(fitted))

    if not fitted:
        sys.stderr.write("nothing could be fitted\n")
        return 1

    pooled = pool_parameters(fitted)
    stored = _assemble(log, fitted, pooled, arguments.exercise_table)

    with session_scope() as session:
        SqlAlchemyMasteryParameterRepository(session).replace_all(stored)

    # Only once the database holds the run. A checkpoint left behind would be picked up by the
    # next run and quietly reused when the intent was to fit again.
    arguments.checkpoint.unlink(missing_ok=True)

    elapsed = time.monotonic() - started
    counts = {FITTED: 0, POOLED: 0}
    for entry in stored:
        counts[entry.source] += 1
    sys.stdout.write(
        f"stored {len(stored)} component(s): {counts[FITTED]} fitted, {counts[POOLED]} pooled "
        f"in {elapsed / 60:.1f} min\n"
    )
    sys.stdout.write(f"pooled parameters: {pooled.render()}\n")
    return 0


class CheckpointMismatchError(MasteryError):
    """The checkpoint on disk was produced by a run configured differently from this one."""

    def __init__(self, path: Path, found: dict[str, object], wanted: dict[str, object]) -> None:
        differing = sorted(key for key in wanted if found.get(key) != wanted[key])
        super().__init__(
            f"{path} was written by a run differing in: {', '.join(differing)}. "
            "Resuming would mix fits produced under different settings."
        )
        self.path = path


def _fingerprint(
    parquet: Path, minimum_students: int, num_fits: int, seed: int
) -> dict[str, object]:
    """What must match for a resume to be sound.

    The parquet's size rather than its checksum: this guards a resume, not a published result,
    and hashing a multi-gigabyte file at the start of every run would cost more than it saves.
    Provenance for results is the reduction report's checksum, recorded separately.
    """
    return {
        "parquet": str(parquet),
        "parquet_bytes": parquet.stat().st_size,
        "minimum_students": minimum_students,
        "num_fits": num_fits,
        "seed": seed,
    }


def _resume(
    path: Path, fingerprint: dict[str, object]
) -> dict[KnowledgeComponentId, BktParameters]:
    if not path.is_file():
        return {}

    fitted: dict[KnowledgeComponentId, BktParameters] = {}
    with path.open(encoding="utf-8") as handle:
        header = json.loads(handle.readline() or "{}")
        if header != fingerprint:
            raise CheckpointMismatchError(path, header, fingerprint)
        for line in handle:
            if not line.strip():
                continue
            record = json.loads(line)
            fitted[KnowledgeComponentId(record["component"])] = BktParameters(
                prior=Probability(record["prior"]),
                learns=Probability(record["learns"]),
                guesses=Probability(record["guesses"]),
                slips=Probability(record["slips"]),
            )
    return fitted


@contextmanager
def _checkpoint_writer(path: Path, fingerprint: dict[str, object]) -> Iterator[TextIO]:
    path.parent.mkdir(parents=True, exist_ok=True)
    existed = path.is_file()
    with path.open("a", encoding="utf-8") as handle:
        if not existed:
            handle.write(json.dumps(fingerprint, sort_keys=True) + "\n")
            handle.flush()
        yield handle


def _append(handle: TextIO, component: KnowledgeComponentId, parameters: BktParameters) -> None:
    handle.write(
        json.dumps(
            {
                "component": component,
                "prior": parameters.prior.value,
                "learns": parameters.learns.value,
                "guesses": parameters.guesses.value,
                "slips": parameters.slips.value,
            },
            sort_keys=True,
        )
        + "\n"
    )
    # Flushed per fit deliberately. A fit costs seconds; the write costs nothing, and the whole
    # point is that the work survives the process not surviving.
    handle.flush()


def _assemble(
    log: AttemptLog,
    fitted: dict[KnowledgeComponentId, BktParameters],
    pooled: BktParameters,
    exercise_table: Path | None,
) -> list[StoredParameters]:
    """One row per graph component, so the tracer never meets a component it has no entry for."""
    components: list[KnowledgeComponentId] = list(fitted)
    if exercise_table is not None and exercise_table.is_file():
        graph, _ = build_graph(exercise_table)
        components = list(graph.components)

    stored: list[StoredParameters] = []
    for component in sorted(set(components) | set(fitted)):
        parameters = fitted.get(component)
        try:
            coverage = log.coverage(component)
            students, opportunities = coverage.students, coverage.opportunities
        except MasteryError:
            students, opportunities = 0, 0
        stored.append(
            StoredParameters(
                component=component,
                parameters=parameters if parameters is not None else pooled,
                source=FITTED if parameters is not None else POOLED,
                students=students,
                opportunities=opportunities,
            )
        )
    return stored


if __name__ == "__main__":
    sys.exit(main())
