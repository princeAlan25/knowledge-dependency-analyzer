"""Study 2: how often the backward tracer names exactly the prerequisite that was removed.

A single accuracy figure would be misleading here. Phase 4 established that the probe budget
changes the diagnosis rather than merely degrading it: a component whose posterior cannot
reach the mastery threshold within the probes it is allowed reads as unmastered, and the walk
carries on past it into knowledge the learner already has. So the study runs the same learners
under a range of budgets and reports the curve. Whatever figure the thesis quotes for the
budget the system ships with is read off that curve, with the rest of the curve beside it.

A wrong answer is not one thing either. Halting earlier than the injected gap means the walk
overshot into mastered prerequisites; halting later means it stopped before reaching the gap
and would reteach something resting on a hole. The two failures have opposite remedies, so
they are counted separately.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import Enum
from statistics import fmean, median

import numpy as np

from kda.domain import KnowledgeComponentId, Probability
from kda.features.backward_tracing import BackwardTracer, Evidence, PrerequisiteSource
from kda.features.diagnostics.probes import ReplayProbeSource
from kda.features.diagnostics.session import DEFAULT_PROBES_PER_COMPONENT, ProbingMasteryProvider
from kda.features.diagnostics.simulation import GraphView, SimulatedLearner
from kda.features.mastery.posterior import BktParameters
from kda.features.mastery.repository import POOLED, StoredParameters

# Geometric, and wide on purpose. A trace visits up to about 25 components, so at five probes
# apiece a session needs well over a hundred before the budget stops binding at all. A range
# that stopped at 45 would report only the starved end of the curve and would look like a
# measurement of the tracer when it was a measurement of the allowance. The shipped default of
# 30 sits inside the range rather than at its edge.
DEFAULT_BUDGETS = (5, 10, 20, 40, 80, 160)

# ADR-0007 chose 0.95, Corbett and Anderson's mastery criterion, and asked that this study
# report across a range rather than at that value alone, so the thesis can argue from a curve.
# The range spans the looser thresholds common in later work up to one stricter than 0.95.
DEFAULT_THRESHOLDS = (0.80, 0.85, 0.90, 0.95, 0.99)

WILSON_Z_95 = 1.959964


class Verdict(Enum):
    EXACT = "exact"
    EARLIER_THAN_GAP = "earlier_than_gap"
    LATER_THAN_GAP = "later_than_gap"
    OFF_PATH = "off_path"
    NO_GAP_NAMED = "no_gap_named"


@dataclass(frozen=True, slots=True)
class TrialOutcome:
    student_id: str
    failed_component: KnowledgeComponentId
    true_gap: KnowledgeComponentId
    named_gap: KnowledgeComponentId | None
    verdict: Verdict
    gap_evidence: Evidence
    probes_served: int
    components_visited: int
    budget_exhausted: bool

    @property
    def exact(self) -> bool:
        return self.verdict is Verdict.EXACT


@dataclass(frozen=True, slots=True)
class BudgetSummary:
    budget: int
    trials: int
    exact: int
    exact_rate: float
    exact_rate_low: float
    exact_rate_high: float
    verdicts: dict[str, int]
    mean_probes: float
    median_probes: float
    mean_visited: float
    budget_exhausted: int
    fitted_trials: int
    fitted_exact: int
    pooled_trials: int
    pooled_exact: int

    def render(self) -> str:
        fitted = _rate(self.fitted_exact, self.fitted_trials)
        pooled = _rate(self.pooled_exact, self.pooled_trials)
        return (
            f"budget {self.budget:>3}  exact {self.exact_rate:.3f} "
            f"[{self.exact_rate_low:.3f}, {self.exact_rate_high:.3f}]  "
            f"probes {self.mean_probes:5.1f}  visited {self.mean_visited:5.1f}  "
            f"fitted {fitted}  pooled {pooled}"
        )


class LocalisationStudy:
    """Everything held fixed across trials, so a trial differs only by learner and budget.

    `view` is the same graph view the learners were simulated from, deliberately. If scoring
    used a second notion of ancestry the study could disagree with its own simulation about
    which components the injected gap unseated, and the resulting accuracy would be measuring
    that disagreement.
    """

    def __init__(
        self,
        graph: PrerequisiteSource,
        view: GraphView,
        stored: Mapping[KnowledgeComponentId, StoredParameters],
        pooled: BktParameters,
        threshold: Probability,
        per_component: int = DEFAULT_PROBES_PER_COMPONENT,
    ) -> None:
        self._graph = graph
        self._view = view
        self._stored = stored
        self._pooled = pooled
        self._threshold = threshold
        self._per_component = per_component

    def run(self, learners: Sequence[SimulatedLearner], budget: int) -> tuple[TrialOutcome, ...]:
        return tuple(self.trial(learner, budget) for learner in learners)

    def trial(self, learner: SimulatedLearner, budget: int) -> TrialOutcome:
        provider = ProbingMasteryProvider(
            stored=self._stored,
            pooled=self._pooled,
            probes=ReplayProbeSource(learner.responses),
            threshold=self._threshold,
            student_id=learner.student_id,
            budget=budget,
            per_component=self._per_component,
        )
        result = BackwardTracer(
            graph=self._graph,
            mastery=provider,
            threshold=self._threshold,
        ).trace(learner.student_id, learner.failed_component)

        return TrialOutcome(
            student_id=learner.student_id,
            failed_component=learner.failed_component,
            true_gap=learner.true_gap,
            named_gap=result.gap,
            verdict=classify(result.gap, learner.true_gap, self._view),
            gap_evidence=evidence_at(learner.true_gap, self._stored),
            probes_served=provider.record.probes_served,
            components_visited=result.visited,
            budget_exhausted=provider.record.budget_exhausted,
        )


def classify(
    named_gap: KnowledgeComponentId | None,
    true_gap: KnowledgeComponentId,
    view: GraphView,
) -> Verdict:
    if named_gap is None:
        return Verdict.NO_GAP_NAMED
    if named_gap == true_gap:
        return Verdict.EXACT
    if named_gap in view.ancestors_of(true_gap):
        return Verdict.EARLIER_THAN_GAP
    if true_gap in view.ancestors_of(named_gap):
        return Verdict.LATER_THAN_GAP
    return Verdict.OFF_PATH


def evidence_at(
    component: KnowledgeComponentId,
    stored: Mapping[KnowledgeComponentId, StoredParameters],
) -> Evidence:
    """Whether a verdict at this component rests on its own fit or on the pooled fallback.

    Reported separately in the summary. A localisation resting on pooled parameters is a
    weaker claim than one resting on parameters the data actually supported, and averaging
    the two would hide that.
    """
    found = stored.get(component)
    if found is None or found.source == POOLED:
        return Evidence.POOLED
    return Evidence.FITTED


def summarise(budget: int, outcomes: Sequence[TrialOutcome]) -> BudgetSummary:
    if not outcomes:
        raise ValueError("a budget with no trials has nothing to summarise")

    exact = sum(1 for outcome in outcomes if outcome.exact)
    low, high = wilson_interval(exact, len(outcomes))
    fitted = [o for o in outcomes if o.gap_evidence is Evidence.FITTED]
    pooled = [o for o in outcomes if o.gap_evidence is not Evidence.FITTED]

    return BudgetSummary(
        budget=budget,
        trials=len(outcomes),
        exact=exact,
        exact_rate=exact / len(outcomes),
        exact_rate_low=low,
        exact_rate_high=high,
        verdicts={
            verdict.value: sum(1 for o in outcomes if o.verdict is verdict) for verdict in Verdict
        },
        mean_probes=fmean(outcome.probes_served for outcome in outcomes),
        median_probes=float(median(outcome.probes_served for outcome in outcomes)),
        mean_visited=fmean(outcome.components_visited for outcome in outcomes),
        budget_exhausted=sum(1 for outcome in outcomes if outcome.budget_exhausted),
        fitted_trials=len(fitted),
        fitted_exact=sum(1 for outcome in fitted if outcome.exact),
        pooled_trials=len(pooled),
        pooled_exact=sum(1 for outcome in pooled if outcome.exact),
    )


def wilson_interval(successes: int, trials: int, z: float = WILSON_Z_95) -> tuple[float, float]:
    """Wilson score interval for a proportion.

    The textbook normal approximation is unusable for this study: with a few hundred trials
    and rates that can sit close to 0 or 1 it returns bounds outside [0, 1], which cannot be
    put in a thesis. Wilson stays inside them and behaves at the extremes.
    """
    if trials <= 0:
        raise ValueError("an interval needs at least one trial")

    proportion = successes / trials
    denominator = 1.0 + z * z / trials
    centre = (proportion + z * z / (2 * trials)) / denominator
    spread = math.sqrt(proportion * (1.0 - proportion) / trials + z * z / (4 * trials * trials))
    margin = z * spread / denominator
    return max(0.0, centre - margin), min(1.0, centre + margin)


def choose_failed_components(
    candidates: Sequence[KnowledgeComponentId], count: int, seed: int
) -> tuple[KnowledgeComponentId, ...]:
    """Sample the components a learner is taken to have failed, without replacement.

    Sorted before sampling so the draw depends on the seed alone and not on the order the
    database happened to return rows in.
    """
    ordered = sorted(set(candidates))
    if not ordered:
        return ()
    generator = np.random.default_rng(seed)
    take = min(count, len(ordered))
    drawn = generator.choice(np.array(ordered, dtype=object), size=take, replace=False)
    return tuple(KnowledgeComponentId(str(name)) for name in drawn)


def _rate(successes: int, trials: int) -> str:
    if trials == 0:
        return "n/a"
    return f"{successes / trials:.3f} (n={trials})"
