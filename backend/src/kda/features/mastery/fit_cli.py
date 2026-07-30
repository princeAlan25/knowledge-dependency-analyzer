"""Fit every fittable component once and store the result.

    uv run --project backend python -m kda.features.mastery.fit_cli

Takes the better part of an hour over the full graph. Components the data cannot support are
stored with pooled parameters and marked as such, so the tracer has an entry for every
component in the graph and can always say which kind of evidence a verdict rests on.
"""

import argparse
import sys
import time
from pathlib import Path

import structlog

from kda.domain import KnowledgeComponentId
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parquet", type=Path, default=DEFAULT_PARQUET)
    parser.add_argument("--exercise-table", type=Path, default=None)
    parser.add_argument("--minimum-students", type=int, default=DEFAULT_MINIMUM_STUDENTS)
    parser.add_argument("--num-fits", type=int, default=5)
    parser.add_argument("--limit", type=int, default=None, help="fit only the first N")
    arguments = parser.parse_args(argv)

    if not arguments.parquet.is_file():
        sys.stderr.write(f"{arguments.parquet} is missing. See docs/runbooks/.\n")
        return 2

    seed = get_settings().random_seed
    log = AttemptLog.from_parquet(arguments.parquet)
    targets = log.fittable(arguments.minimum_students)
    if arguments.limit:
        targets = targets[: arguments.limit]

    fitted: dict[KnowledgeComponentId, BktParameters] = {}
    started = time.monotonic()
    for index, component in enumerate(targets, start=1):
        try:
            fitted[component] = fit_component(
                log,
                component,
                seed=seed,
                num_fits=arguments.num_fits,
                minimum_students=arguments.minimum_students,
            )
        except MasteryError as error:
            logger.warning("fit_failed", component=component, reason=type(error).__name__)
        if index % 25 == 0:
            logger.info("fit_progress", done=index, of=len(targets), fitted=len(fitted))

    if not fitted:
        sys.stderr.write("nothing could be fitted\n")
        return 1

    pooled = pool_parameters(fitted)
    stored = _assemble(log, fitted, pooled, arguments.exercise_table)

    with session_scope() as session:
        SqlAlchemyMasteryParameterRepository(session).replace_all(stored)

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
