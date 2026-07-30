"""The backward walk from a failed component to the earliest unmastered prerequisite.

The gap is not simply the deepest unmastered ancestor. It is an unmastered component whose
own prerequisites are all mastered: the earliest thing the learner does not know but is
already equipped to learn. Halting anywhere shallower reteaches something resting on a hole;
halting anywhere deeper names knowledge the learner already has.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from typing import Protocol

import structlog

from kda.domain import KnowledgeComponentId, Probability
from kda.features.backward_tracing.errors import (
    TraceDepthExceededError,
    UnknownStartComponentError,
)

logger = structlog.get_logger(__name__)

DEFAULT_DEPTH_LIMIT = 200


class Evidence(Enum):
    """How much weight the mastery estimate at a component can bear."""

    FITTED = "fitted"
    POOLED = "pooled"
    NONE = "none"


@dataclass(frozen=True, slots=True)
class MasteryEvidence:
    posterior: Probability
    evidence: Evidence


class MasteryProvider(Protocol):
    def mastery(self, student_id: str, component: KnowledgeComponentId) -> MasteryEvidence: ...


class PrerequisiteSource(Protocol):
    def direct_prerequisites(
        self, component: KnowledgeComponentId
    ) -> tuple[KnowledgeComponentId, ...]: ...

    def __contains__(self, component: KnowledgeComponentId) -> bool: ...


class HaltReason(Enum):
    GAP_FOUND = "gap_found"
    ALL_MASTERED = "all_mastered"


@dataclass(frozen=True, slots=True)
class TraceStep:
    component: KnowledgeComponentId
    depth: int
    posterior: Probability
    evidence: Evidence
    mastered: bool

    def render(self) -> str:
        verdict = "mastered" if self.mastered else "NOT mastered"
        return (
            f"{'  ' * self.depth}{self.component} "
            f"p={self.posterior} [{self.evidence.value}] {verdict}"
        )


@dataclass(frozen=True, slots=True)
class TraceResult:
    student_id: str
    failed_component: KnowledgeComponentId
    halt_reason: HaltReason
    gap: KnowledgeComponentId | None
    steps: tuple[TraceStep, ...]
    threshold: Probability

    @property
    def visited(self) -> int:
        return len(self.steps)

    def explain(self) -> str:
        """The audit trail. Every halt has to be explainable to the teacher acting on it."""
        lines = [
            f"student {self.student_id} failed {self.failed_component}",
            f"threshold {self.threshold}, visited {self.visited} component(s)",
        ]
        lines.extend(step.render() for step in self.steps)
        if self.gap is None:
            lines.append("no unmastered prerequisite found")
        else:
            lines.append(f"earliest unmastered prerequisite: {self.gap}")
        return "\n".join(lines)


class BackwardTracer:
    def __init__(
        self,
        graph: PrerequisiteSource,
        mastery: MasteryProvider,
        threshold: Probability,
        depth_limit: int = DEFAULT_DEPTH_LIMIT,
    ) -> None:
        self._graph = graph
        self._mastery = mastery
        self._threshold = threshold
        self._depth_limit = depth_limit

    def trace(self, student_id: str, failed_component: KnowledgeComponentId) -> TraceResult:
        if failed_component not in self._graph:
            raise UnknownStartComponentError(failed_component)

        steps: list[TraceStep] = []
        # Visited is keyed by component, not by path. A component reachable by two routes is
        # assessed once; re-examining it could not change the verdict and would make the walk
        # exponential on a graph with as much diamond structure as this one.
        assessed: dict[KnowledgeComponentId, bool] = {}

        gap = self._walk(
            student_id=student_id,
            component=failed_component,
            depth=0,
            steps=steps,
            assessed=assessed,
            start=failed_component,
        )

        result = TraceResult(
            student_id=student_id,
            failed_component=failed_component,
            halt_reason=HaltReason.GAP_FOUND if gap else HaltReason.ALL_MASTERED,
            gap=gap,
            steps=tuple(steps),
            threshold=self._threshold,
        )
        logger.info(
            "backward_trace_complete",
            student_id=student_id,
            failed_component=failed_component,
            gap=gap,
            halt_reason=result.halt_reason.value,
            visited=result.visited,
            threshold=self._threshold.value,
        )
        return result

    def _walk(
        self,
        student_id: str,
        component: KnowledgeComponentId,
        depth: int,
        steps: list[TraceStep],
        assessed: dict[KnowledgeComponentId, bool],
        start: KnowledgeComponentId,
    ) -> KnowledgeComponentId | None:
        if len(steps) > self._depth_limit:
            raise TraceDepthExceededError(start, self._depth_limit, len(steps))

        if component in assessed:
            return None

        evidence = self._mastery.mastery(student_id, component)
        mastered = evidence.posterior.exceeds(self._threshold)
        assessed[component] = mastered
        steps.append(
            TraceStep(
                component=component,
                depth=depth,
                posterior=evidence.posterior,
                evidence=evidence.evidence,
                mastered=mastered,
            )
        )

        if mastered:
            return None

        # Unmastered. Sorted so the walk is reproducible; an unsorted iteration would let two
        # runs on identical data name different components when several are unmastered.
        for prerequisite in sorted(self._graph.direct_prerequisites(component)):
            earlier = self._walk(
                student_id=student_id,
                component=prerequisite,
                depth=depth + 1,
                steps=steps,
                assessed=assessed,
                start=start,
            )
            if earlier is not None:
                return earlier

        # Unmastered with every prerequisite mastered, or with none at all: the learner is
        # equipped to learn this and has not. That is the gap.
        return component


def first_unmastered(steps: Sequence[TraceStep]) -> TraceStep | None:
    for step in steps:
        if not step.mastered:
            return step
    return None
