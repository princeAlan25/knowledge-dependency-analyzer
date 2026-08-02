"""Simulated learners with a known missing prerequisite, for measuring gap localisation.

Study 2 asks how often the tracer names exactly the component that was removed. That needs
learners whose true gap is known by construction, which no real log can give: a real learner's
actual gap is what the system is trying to infer, so using them would beg the question.

A simulated learner has mastered everything except one injected component and whatever depends
on it. Their responses are then generated from the component's own fitted BKT parameters, so
the evidence the tracer sees has the statistical shape of real responses at that component
rather than being uniformly right or wrong.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np

from kda.domain import KnowledgeComponentId
from kda.features.mastery.posterior import BktParameters

DEFAULT_RESPONSES_PER_COMPONENT = 8


@dataclass(frozen=True, slots=True)
class SimulatedLearner:
    """A learner whose true gap is known because it was chosen, not inferred."""

    student_id: str
    true_gap: KnowledgeComponentId
    failed_component: KnowledgeComponentId
    mastered: frozenset[KnowledgeComponentId]
    responses: dict[tuple[str, KnowledgeComponentId], list[bool]]

    def has_mastered(self, component: KnowledgeComponentId) -> bool:
        return component in self.mastered


class GraphView:
    """The slice of graph structure a simulation needs, kept narrow deliberately."""

    def __init__(
        self,
        ancestors: Mapping[KnowledgeComponentId, Sequence[KnowledgeComponentId]],
        components: Sequence[KnowledgeComponentId],
    ) -> None:
        self._ancestors = ancestors
        self._components = list(components)

    def ancestors_of(self, component: KnowledgeComponentId) -> tuple[KnowledgeComponentId, ...]:
        return tuple(self._ancestors.get(component, ()))

    def descendants_of(self, component: KnowledgeComponentId) -> tuple[KnowledgeComponentId, ...]:
        return tuple(
            other for other in self._components if component in self._ancestors.get(other, ())
        )


def simulate_learner(
    student_id: str,
    true_gap: KnowledgeComponentId,
    failed_component: KnowledgeComponentId,
    graph: GraphView,
    parameters: Mapping[KnowledgeComponentId, BktParameters],
    seed: int,
    responses_per_component: int = DEFAULT_RESPONSES_PER_COMPONENT,
) -> SimulatedLearner:
    """Build one learner who has mastered everything except `true_gap` and its dependents.

    Responses are drawn from each component's own parameters: a master answers correctly with
    probability 1 - slip, a non-master with probability guess. Using the component's fitted
    values rather than fixed rates means an easy component still looks easy and a component
    with a high guess rate still yields noisy evidence, which is what makes the resulting
    accuracy figure mean anything.
    """
    generator = np.random.default_rng(seed)

    unmastered = {true_gap, *graph.descendants_of(true_gap)}
    relevant = {failed_component, *graph.ancestors_of(failed_component)}
    mastered = frozenset(component for component in relevant if component not in unmastered)

    responses: dict[tuple[str, KnowledgeComponentId], list[bool]] = {}
    for component in sorted(relevant):
        component_parameters = parameters.get(component)
        if component_parameters is None:
            continue
        knows = component in mastered
        rate = (
            1.0 - component_parameters.slips.value if knows else component_parameters.guesses.value
        )
        draws = generator.random(responses_per_component)
        responses[(student_id, component)] = [bool(value < rate) for value in draws]

    return SimulatedLearner(
        student_id=student_id,
        true_gap=true_gap,
        failed_component=failed_component,
        mastered=mastered,
        responses=responses,
    )


def choose_injected_gaps(
    failed_component: KnowledgeComponentId,
    graph: GraphView,
    parameters: Mapping[KnowledgeComponentId, BktParameters],
    count: int,
    seed: int,
) -> tuple[KnowledgeComponentId, ...]:
    """Pick components to remove, drawn only from ancestors that can be estimated.

    Injecting a gap at a component with no parameters would measure the pooled fallback rather
    than the tracer, so those are excluded and the exclusion is reported alongside the result.
    """
    candidates = sorted(
        component for component in graph.ancestors_of(failed_component) if component in parameters
    )
    if not candidates:
        return ()
    generator = np.random.default_rng(seed)
    take = min(count, len(candidates))
    chosen = generator.choice(np.array(candidates, dtype=object), size=take, replace=False)
    return tuple(KnowledgeComponentId(str(name)) for name in chosen)
