"""Alternative ways of naming the concept to reteach, so the tracer's figure has a comparator.

Study 2 measures how often the backward tracer names exactly the prerequisite that was removed.
On its own that number settles nothing. A localisation rate is good or useless entirely
depending on what the alternatives manage, and a thesis arguing that the traversal earns its
place has to show what happens without it.

Every strategy here answers the same question about the same simulated learner under the same
probe budget, using the same BKT estimator and the same mastery threshold. Only the search
differs: which concepts get asked about, in what order, and when to stop. Holding the estimator
fixed is what makes the comparison a statement about the traversal rather than about the
mastery model underneath it.

The set spans the two things worth knowing:

  - Three strategies spend no probes at all. They say what accuracy is available for free, and
    the tracer has to beat them by enough to justify asking a learner anything.
  - One probes every estimable ancestor and then applies the tracer's own decision rule. It
    says what that rule achieves when search costs nothing, so the distance between it and the
    tracer is the price of searching adaptively rather than exhaustively.

A defensible result is the tracer sitting above the free strategies on accuracy and well below
the exhaustive one on questions asked. A tracer that merely matched the free strategies would
mean the walk is decoration, and that is a finding this study has to be able to return.
"""

import zlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

import numpy as np

from kda.domain import KnowledgeComponentId, Probability
from kda.features.backward_tracing import BackwardTracer, PrerequisiteSource
from kda.features.diagnostics.probes import ReplayProbeSource
from kda.features.diagnostics.session import DEFAULT_PROBES_PER_COMPONENT, ProbingMasteryProvider
from kda.features.diagnostics.simulation import GraphView, SimulatedLearner
from kda.features.mastery.posterior import BktParameters
from kda.features.mastery.repository import StoredParameters


@dataclass(frozen=True, slots=True)
class Diagnosis:
    """One strategy's answer for one learner, with what it cost to reach it.

    `components_assessed` counts concepts the strategy actually probed, not concepts it
    considered. A strategy that names a concept without asking the learner anything assessed
    nothing, and recording it as having visited the graph would flatter it.
    """

    named_gap: KnowledgeComponentId | None
    probes_served: int
    components_assessed: int
    budget_exhausted: bool


class LocalisationStrategy(Protocol):
    """How a diagnosis is arrived at. The tracer is one of these, not a special case."""

    @property
    def name(self) -> str: ...

    def diagnose(self, learner: SimulatedLearner, budget: int) -> Diagnosis: ...


def estimable_ancestors(
    learner: SimulatedLearner,
    view: GraphView,
    stored: Mapping[KnowledgeComponentId, StoredParameters],
) -> tuple[KnowledgeComponentId, ...]:
    """The concepts any strategy may name, sorted so a draw depends on the seed alone.

    Restricted to ancestors carrying stored parameters, matching the restriction the injected
    gap was drawn under. Letting a baseline name a concept the gap could never have been placed
    at would score it against a question the study never asks.
    """
    return tuple(
        sorted(
            component
            for component in view.ancestors_of(learner.failed_component)
            if component in stored
        )
    )


def earliest_of(
    candidates: Sequence[KnowledgeComponentId], view: GraphView
) -> KnowledgeComponentId | None:
    """The most ancestral concepts in a set: those no other member is a prerequisite of.

    Ties are broken alphabetically. Arbitrary, but reproducible, and the same rule the tracer
    applies when several prerequisites of one concept are unmastered.
    """
    inside = set(candidates)
    roots = sorted(
        component for component in inside if not inside.intersection(view.ancestors_of(component))
    )
    return roots[0] if roots else None


class ReteachFailedComponent:
    """Name the concept the learner failed. What happens today, with no diagnostic at all.

    Scores zero by construction, because the study injects the gap at an ancestor and never at
    the failed concept itself. Included anyway, and read as a burden figure rather than an
    accuracy one: it is the only strategy that asks the learner nothing, and it is the practice
    the system proposes to replace, so the thesis has to state its cost as well as name it.
    """

    name = "reteach_failed"

    def diagnose(self, learner: SimulatedLearner, budget: int) -> Diagnosis:
        del budget
        return Diagnosis(
            named_gap=learner.failed_component,
            probes_served=0,
            components_assessed=0,
            budget_exhausted=False,
        )


class RandomEstimableAncestor:
    """Name a prerequisite at random. The chance line the tracer has to clear.

    This is the comparator that matters most. Its rate is roughly one over the number of
    estimable ancestors, so it says what a diagnosis is worth before any evidence is gathered.
    A tracer whose confidence interval overlaps this one has not been shown to work.
    """

    name = "random_ancestor"

    def __init__(
        self,
        view: GraphView,
        stored: Mapping[KnowledgeComponentId, StoredParameters],
        seed: int,
    ) -> None:
        self._view = view
        self._stored = stored
        self._seed = seed

    def diagnose(self, learner: SimulatedLearner, budget: int) -> Diagnosis:
        del budget
        candidates = estimable_ancestors(learner, self._view, self._stored)
        named = None
        if candidates:
            # Seeded from the learner's identifier rather than from a running counter, so a
            # trial draws the same concept whichever order the learners are processed in.
            generator = np.random.default_rng(
                [self._seed, zlib.crc32(learner.student_id.encode("utf-8"))]
            )
            named = candidates[int(generator.integers(len(candidates)))]
        return Diagnosis(
            named_gap=named,
            probes_served=0,
            components_assessed=0,
            budget_exhausted=False,
        )


class DeepestEstimableAncestor:
    """Name the most foundational prerequisite, without assessing anything.

    A real heuristic rather than a straw one: it is what a teacher reaching for the earliest
    thing in the syllabus would do. It uses graph structure and no evidence, so the distance
    between it and the tracer is what asking the learner buys.
    """

    name = "deepest_ancestor"

    def __init__(
        self,
        view: GraphView,
        stored: Mapping[KnowledgeComponentId, StoredParameters],
    ) -> None:
        self._view = view
        self._stored = stored

    def diagnose(self, learner: SimulatedLearner, budget: int) -> Diagnosis:
        del budget
        candidates = estimable_ancestors(learner, self._view, self._stored)
        return Diagnosis(
            named_gap=earliest_of(candidates, self._view),
            probes_served=0,
            components_assessed=0,
            budget_exhausted=False,
        )


class ExhaustiveEarliestUnmastered:
    """Probe every estimable ancestor, then apply the tracer's rule to everything it learned.

    The tracer's decision - name the earliest concept below the threshold - with the search
    removed. It sees at least as much evidence as the tracer for the same budget, so it bounds
    what that rule can do, and the questions it asks bound what the adaptive walk saves.

    The budget still binds. Once it is spent the remaining concepts are answered from their
    priors, exactly as they would be in a real session, so this is a strategy a learner could
    actually sit through rather than an oracle.
    """

    name = "exhaustive_earliest"

    def __init__(
        self,
        view: GraphView,
        stored: Mapping[KnowledgeComponentId, StoredParameters],
        pooled: BktParameters,
        threshold: Probability,
        per_component: int = DEFAULT_PROBES_PER_COMPONENT,
    ) -> None:
        self._view = view
        self._stored = stored
        self._pooled = pooled
        self._threshold = threshold
        self._per_component = per_component

    def diagnose(self, learner: SimulatedLearner, budget: int) -> Diagnosis:
        provider = ProbingMasteryProvider(
            stored=self._stored,
            pooled=self._pooled,
            probes=ReplayProbeSource(learner.responses),
            threshold=self._threshold,
            student_id=learner.student_id,
            budget=budget,
            per_component=self._per_component,
        )
        candidates = estimable_ancestors(learner, self._view, self._stored)
        unmastered = [
            component
            for component in candidates
            if not provider.mastery(learner.student_id, component).posterior.exceeds(
                self._threshold
            )
        ]
        return Diagnosis(
            named_gap=earliest_of(unmastered, self._view),
            probes_served=provider.record.probes_served,
            components_assessed=len(candidates),
            budget_exhausted=provider.record.budget_exhausted,
        )


class BackwardWalk:
    """The system: walk back from the failed concept and halt at the first unmastered one."""

    name = "backward_tracer"

    def __init__(
        self,
        graph: PrerequisiteSource,
        stored: Mapping[KnowledgeComponentId, StoredParameters],
        pooled: BktParameters,
        threshold: Probability,
        per_component: int = DEFAULT_PROBES_PER_COMPONENT,
    ) -> None:
        self._graph = graph
        self._stored = stored
        self._pooled = pooled
        self._threshold = threshold
        self._per_component = per_component

    def diagnose(self, learner: SimulatedLearner, budget: int) -> Diagnosis:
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

        return Diagnosis(
            named_gap=result.gap,
            probes_served=provider.record.probes_served,
            components_assessed=result.visited,
            budget_exhausted=provider.record.budget_exhausted,
        )
