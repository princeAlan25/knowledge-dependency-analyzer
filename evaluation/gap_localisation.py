"""Study 2: gap-localisation accuracy of the backward tracer, measured against probe budget.

Real learners cannot supply this number. A real learner's actual missing prerequisite is the
thing the system exists to infer, so scoring the tracer against it would assume the answer.
The study therefore injects a gap it chose, into a learner it generated, and asks whether the
tracer names that component and no other.

What the number does and does not cover is worth stating plainly, because it is the first
thing a panel will press on. It measures the traversal, the halt condition and the probe
budget working together on responses drawn from parameters fitted to Junyi. It does not
measure how well BKT models real people; study 1 does that, separately.

Runs against the persisted graph and the fitted parameters, so ingestion and the fit must
have been run first:

    docker compose up -d
    uv run --project backend python evaluation/gap_localisation.py

A timestamped artifact goes to evaluation/results/ recording the metric, the commit, the seed,
the dataset provenance and every configuration value that moves the result, as section 3 of
the charter requires. Only aggregate results and the mis-localisations are recorded per
budget: the run is deterministic given the seed, so the per-trial detail is reproducible by
re-running rather than something the artifact has to carry.
"""

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from statistics import fmean

REPOSITORY = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPOSITORY / "backend" / "src"))

from sqlalchemy.exc import SQLAlchemyError  # noqa: E402

from kda.domain import KnowledgeComponentId, Probability  # noqa: E402
from kda.features.diagnostics import (  # noqa: E402
    DEFAULT_BUDGETS,
    DEFAULT_PROBES_PER_COMPONENT,
    DEFAULT_RESPONSES_PER_COMPONENT,
    DEFAULT_THRESHOLDS,
    BackwardWalk,
    BudgetSummary,
    DeepestEstimableAncestor,
    ExhaustiveEarliestUnmastered,
    GraphView,
    LocalisationStrategy,
    LocalisationStudy,
    RandomEstimableAncestor,
    ReteachFailedComponent,
    SimulatedLearner,
    TrialOutcome,
    choose_failed_components,
    choose_injected_gaps,
    evidence_at,
    simulate_learner,
    summarise,
)
from kda.features.knowledge_graph import (  # noqa: E402
    PrerequisiteGraph,
    SqlAlchemyKnowledgeGraphRepository,
)
from kda.features.mastery.posterior import BktParameters  # noqa: E402
from kda.features.mastery.repository import (  # noqa: E402
    FITTED,
    SqlAlchemyMasteryParameterRepository,
    StoredParameters,
    pool_parameters,
)
from kda.platform.config import get_settings  # noqa: E402
from kda.platform.database import session_scope  # noqa: E402
from kda.platform.provenance import current_commit, dataset_provenance  # noqa: E402

DATA = REPOSITORY / "backend" / "data" / "raw"
REDUCTION_REPORT = DATA / "junyi_problem_log.report.json"
RESULTS = REPOSITORY / "evaluation" / "results"

# A component with only one or two prerequisites gives the walk almost nothing to get wrong,
# so including them would inflate the figure without the tracer having done anything. Recorded
# in the artifact because it is a choice that moves the result.
DEFAULT_MINIMUM_ANCESTORS = 3


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=get_settings().random_seed)
    parser.add_argument("--learners", type=int, default=200)
    parser.add_argument("--budgets", type=int, nargs="+", default=list(DEFAULT_BUDGETS))
    parser.add_argument("--probes-per-component", type=int, default=DEFAULT_PROBES_PER_COMPONENT)
    # Defaults to the probe allowance rather than to the simulation's own constant. A learner
    # holding fewer opportunities than the session is allowed to ask for would run out of
    # probes before the allowance ran out, and the study would then be measuring a limit of
    # the simulator instead of a limit of the diagnostic.
    parser.add_argument("--responses-per-component", type=int, default=None)
    parser.add_argument("--minimum-ancestors", type=int, default=DEFAULT_MINIMUM_ANCESTORS)
    parser.add_argument("--thresholds", type=float, nargs="+", default=list(DEFAULT_THRESHOLDS))
    # The threshold the per-trial detail is recorded for, and the one the README quotes.
    parser.add_argument(
        "--reference-threshold", type=float, default=get_settings().mastery_threshold
    )
    parser.add_argument(
        "--skip-baselines",
        action="store_true",
        help=(
            "measure the tracer alone. Faster, but the resulting artifact carries a "
            "localisation rate with nothing to read it against"
        ),
    )
    arguments = parser.parse_args(argv)
    responses_per_component = arguments.responses_per_component or max(
        arguments.probes_per_component, DEFAULT_RESPONSES_PER_COMPONENT
    )

    try:
        graph, stored = _load()
    except SQLAlchemyError as error:
        sys.stderr.write(
            f"could not read the graph and parameters: {error}\n"
            "Start PostgreSQL and run ingestion and the fit first.\n"
        )
        return 2

    fitted = {c: s.parameters for c, s in stored.items() if s.source == FITTED}
    if not fitted:
        sys.stderr.write("no fitted parameters are stored; run the fit before this study.\n")
        return 2
    pooled = pool_parameters(fitted)
    parameters = {component: entry.parameters for component, entry in stored.items()}

    view = _view_of(graph)
    candidates = _candidate_failures(graph, view, parameters, arguments.minimum_ancestors)
    if not candidates:
        sys.stderr.write(
            f"no component has {arguments.minimum_ancestors} estimable prerequisites; "
            "lower --minimum-ancestors or check the ingested graph.\n"
        )
        return 2

    started = datetime.now(UTC)
    learners = _simulate(
        candidates=candidates,
        view=view,
        parameters=parameters,
        count=arguments.learners,
        seed=arguments.seed,
        responses_per_component=responses_per_component,
    )
    budgets = sorted(set(arguments.budgets))
    reference = arguments.reference_threshold
    measured: list[tuple[float, list[tuple[BudgetSummary, tuple[TrialOutcome, ...]]]]] = []
    for threshold in sorted(set(arguments.thresholds)):
        walk = BackwardWalk(
            graph=graph,
            stored=stored,
            pooled=pooled,
            threshold=Probability(threshold),
            per_component=arguments.probes_per_component,
        )
        study = LocalisationStudy(strategy=walk, view=view, stored=stored)
        rows = []
        for budget in budgets:
            outcomes = study.run(learners, budget)
            rows.append((summarise(budget, outcomes), outcomes))
        measured.append((threshold, rows))

    compared = _compare(
        strategies=_baselines(
            view=view,
            graph=graph,
            stored=stored,
            pooled=pooled,
            threshold=Probability(reference),
            per_component=arguments.probes_per_component,
            seed=arguments.seed,
        )
        if not arguments.skip_baselines
        else (),
        learners=learners,
        budgets=budgets,
        view=view,
        stored=stored,
    )
    finished = datetime.now(UTC)

    artifact = {
        "study": "gap_localisation",
        "started_utc": started.isoformat(),
        "finished_utc": finished.isoformat(),
        "duration_seconds": round((finished - started).total_seconds(), 1),
        "commit": current_commit(REPOSITORY),
        "seed": arguments.seed,
        "dataset": dataset_provenance(REDUCTION_REPORT),
        "configuration": {
            "learners_requested": arguments.learners,
            "learners_simulated": len(learners),
            "budgets": budgets,
            "thresholds": [threshold for threshold, _ in measured],
            "reference_threshold": reference,
            "probes_per_component": arguments.probes_per_component,
            "responses_per_component": responses_per_component,
            "minimum_estimable_ancestors": arguments.minimum_ancestors,
            "components_in_graph": len(graph),
            "edges_in_graph": len(graph.edges),
            "parameters_fitted": len(fitted),
            "parameters_pooled": len(stored) - len(fitted),
            "candidate_failed_components": len(candidates),
        },
        "learners": [
            {
                "student_id": learner.student_id,
                "failed_component": learner.failed_component,
                "true_gap": learner.true_gap,
                "gap_evidence": evidence_at(learner.true_gap, stored).value,
            }
            for learner in learners
        ],
        # Nested by threshold. Per-trial detail is carried only for the reference threshold:
        # it supports the headline, while the sweep needs aggregates alone, and repeating it
        # across every threshold would inflate the artifact for nothing.
        "per_threshold": [
            {
                "threshold": threshold,
                "per_budget": [
                    _budget_record(summary, outcomes, stored, detailed=threshold == reference)
                    for summary, outcomes in rows
                ],
            }
            for threshold, rows in measured
        ],
        # The same learners diagnosed by strategies that are not the tracer, at the reference
        # threshold only. This is what makes the headline a comparison rather than a bare rate:
        # three of these ask the learner nothing, so they say what accuracy costs zero probes,
        # and one probes every ancestor, so it says what the tracer's rule achieves when search
        # is free. Absent from the artifact entirely when --skip-baselines was passed, rather
        # than present and empty, because an empty comparison and an unrun one are different
        # claims.
        **(
            {
                "baseline_threshold": reference,
                "per_strategy": [
                    {
                        "strategy": name,
                        "per_budget": [
                            _budget_record(summary, outcomes, stored, detailed=False)
                            for summary, outcomes in rows
                        ],
                    }
                    for name, rows in compared
                ],
            }
            if compared
            else {}
        ),
    }

    RESULTS.mkdir(parents=True, exist_ok=True)
    stamp = started.strftime("%Y%m%dT%H%M%SZ")
    destination = RESULTS / f"gap_localisation_{stamp}.json"
    destination.write_text(json.dumps(artifact, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    for threshold, rows in measured:
        marker = "  (reference)" if threshold == reference else ""
        sys.stdout.write(f"threshold {threshold}{marker}\n")
        for summary, _ in rows:
            sys.stdout.write(f"  {summary.render()}\n")

    if compared:
        sys.stdout.write(f"\nagainst the alternatives, at threshold {reference}\n")
        for name, rows in compared:
            for summary, _ in rows:
                sys.stdout.write(f"  {summary.render()}\n")
            del name

    sys.stdout.write(f"artifact {destination}\n")
    return 0


def _baselines(
    view: GraphView,
    graph: PrerequisiteGraph,
    stored: Mapping[KnowledgeComponentId, StoredParameters],
    pooled: BktParameters,
    threshold: Probability,
    per_component: int,
    seed: int,
) -> tuple[LocalisationStrategy, ...]:
    """Everything the tracer is measured against, plus the tracer itself.

    The tracer is re-run here rather than reusing its row from the threshold sweep. The rows
    are identical, and that is the point: a comparison table assembled from two different code
    paths invites the question of whether the paths agree, and re-running costs seconds.
    """
    return (
        ReteachFailedComponent(),
        RandomEstimableAncestor(view=view, stored=stored, seed=seed),
        DeepestEstimableAncestor(view=view, stored=stored),
        ExhaustiveEarliestUnmastered(
            view=view,
            stored=stored,
            pooled=pooled,
            threshold=threshold,
            per_component=per_component,
        ),
        BackwardWalk(
            graph=graph,
            stored=stored,
            pooled=pooled,
            threshold=threshold,
            per_component=per_component,
        ),
    )


def _compare(
    strategies: Sequence[LocalisationStrategy],
    learners: Sequence[SimulatedLearner],
    budgets: Sequence[int],
    view: GraphView,
    stored: Mapping[KnowledgeComponentId, StoredParameters],
) -> list[tuple[str, list[tuple[BudgetSummary, tuple[TrialOutcome, ...]]]]]:
    compared = []
    for strategy in strategies:
        rows = []
        for budget in budgets:
            outcomes = LocalisationStudy(strategy=strategy, view=view, stored=stored).run(
                learners, budget
            )
            rows.append((summarise(budget, outcomes), outcomes))
        compared.append((strategy.name, rows))
    return compared


def _budget_record(
    summary: BudgetSummary,
    outcomes: Sequence[TrialOutcome],
    stored: Mapping[KnowledgeComponentId, StoredParameters],
    detailed: bool,
) -> dict[str, object]:
    record: dict[str, object] = dict(asdict(summary))
    if detailed:
        record["gap_parameters_by_verdict"] = _gap_parameters(outcomes, stored)
        record["misses"] = [_miss(outcome) for outcome in outcomes if not outcome.exact]
    return record


def _load() -> tuple[PrerequisiteGraph, dict[KnowledgeComponentId, StoredParameters]]:
    with session_scope() as session:
        graph = SqlAlchemyKnowledgeGraphRepository(session).load_graph()
        stored = dict(SqlAlchemyMasteryParameterRepository(session).load_all())
    return graph, stored


def _view_of(graph: PrerequisiteGraph) -> GraphView:
    """The ancestry the simulation and the scoring both read, computed once from one source."""
    return GraphView(
        {component: graph.ancestors(component) for component in graph.components},
        graph.components,
    )


def _candidate_failures(
    graph: PrerequisiteGraph,
    view: GraphView,
    parameters: Mapping[KnowledgeComponentId, BktParameters],
    minimum_ancestors: int,
) -> tuple[KnowledgeComponentId, ...]:
    return tuple(
        component
        for component in graph.components
        if sum(1 for a in view.ancestors_of(component) if a in parameters) >= minimum_ancestors
    )


def _simulate(
    candidates: Sequence[KnowledgeComponentId],
    view: GraphView,
    parameters: Mapping[KnowledgeComponentId, BktParameters],
    count: int,
    seed: int,
    responses_per_component: int,
) -> tuple[SimulatedLearner, ...]:
    """One learner per sampled failure, each with its own derived seed.

    Deriving the per-learner seed from the index rather than reusing the master seed keeps two
    learners from receiving identical response patterns, which would make the study measure
    graph topology while appearing to measure diagnostic accuracy.
    """
    failures = choose_failed_components(candidates, count=count, seed=seed)
    learners: list[SimulatedLearner] = []
    for index, failed in enumerate(failures):
        trial_seed = seed + index
        gaps = choose_injected_gaps(failed, view, parameters, count=1, seed=trial_seed)
        if not gaps:
            continue
        learners.append(
            simulate_learner(
                student_id=f"sim{index:04d}",
                true_gap=gaps[0],
                failed_component=failed,
                graph=view,
                parameters=parameters,
                seed=trial_seed,
                responses_per_component=responses_per_component,
            )
        )
    return tuple(learners)


def _gap_parameters(
    outcomes: Sequence[TrialOutcome],
    stored: Mapping[KnowledgeComponentId, StoredParameters],
) -> dict[str, dict[str, float]]:
    """Mean fitted parameters at the injected gap, grouped by how the trial came out.

    This is what explains the headline rather than merely reporting it. A component whose
    fitted guess rate is high cannot be shown unmastered by any number of probes, because an
    unmastered learner answers it correctly nearly as often as a master does. Grouping the
    parameters at the gap by verdict shows whether that is what separates the localisations
    that succeed from the ones that halt too late.
    """
    grouped: dict[str, list[StoredParameters]] = {}
    for outcome in outcomes:
        found = stored.get(outcome.true_gap)
        if found is not None:
            grouped.setdefault(outcome.verdict.value, []).append(found)

    return {
        verdict: {
            "n": float(len(entries)),
            "prior": fmean(entry.parameters.prior.value for entry in entries),
            "learns": fmean(entry.parameters.learns.value for entry in entries),
            "guesses": fmean(entry.parameters.guesses.value for entry in entries),
            "slips": fmean(entry.parameters.slips.value for entry in entries),
        }
        for verdict, entries in sorted(grouped.items())
    }


def _miss(outcome: TrialOutcome) -> dict[str, str]:
    return {
        "student_id": outcome.student_id,
        "failed_component": outcome.failed_component,
        "true_gap": outcome.true_gap,
        "named_gap": outcome.named_gap or "",
        "verdict": outcome.verdict.value,
    }


if __name__ == "__main__":
    sys.exit(main())
