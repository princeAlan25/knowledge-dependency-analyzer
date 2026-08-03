"""What an expert did with each proposed edge.

This is the evidence. The claim under test is that an LLM can bootstrap a prerequisite graph
that human experts then validate, and it stands or falls on what the experts actually said, so
a verdict records who gave it, when, on which candidate edge, and optionally why.

A reviewer can reverse an edge as well as accept or reject it. That third option matters: an
LLM that identifies the right pair of related concepts but gets the direction wrong is failing
differently from one that invents a relation, and collapsing the two would hide the difference
the thesis is most likely to be asked about.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from kda.domain import KnowledgeComponentId
from kda.features.curriculum_authoring.refinement import CandidateGraph
from kda.features.knowledge_graph import PrerequisiteEdge, PrerequisiteGraph


class Verdict(Enum):
    ACCEPT = "accept"
    """The relation holds as proposed."""

    REJECT = "reject"
    """No prerequisite relation between these concepts, in either direction."""

    REVERSE = "reverse"
    """The relation holds, but the other way round."""


@dataclass(frozen=True, slots=True)
class EdgeReview:
    reviewer: str
    prerequisite: KnowledgeComponentId
    dependent: KnowledgeComponentId
    verdict: Verdict
    reviewed_at: datetime
    note: str = ""

    @property
    def pair(self) -> tuple[KnowledgeComponentId, KnowledgeComponentId]:
        return (self.prerequisite, self.dependent)

    def render(self) -> str:
        rendered = f"{self.prerequisite} -> {self.dependent}: {self.verdict.value}"
        return f"{rendered} ({self.note})" if self.note else rendered


@dataclass(frozen=True, slots=True)
class ValidatedGraph:
    """The candidate graph after one reviewer's verdicts have been applied."""

    reviewer: str
    graph: PrerequisiteGraph
    accepted: tuple[PrerequisiteEdge, ...]
    rejected: tuple[PrerequisiteEdge, ...]
    reversed_edges: tuple[PrerequisiteEdge, ...]
    unreviewed: tuple[PrerequisiteEdge, ...]

    @property
    def reviewed(self) -> int:
        return len(self.accepted) + len(self.rejected) + len(self.reversed_edges)

    def render(self) -> str:
        return (
            f"{self.reviewer}: {len(self.accepted)} accepted, {len(self.rejected)} rejected, "
            f"{len(self.reversed_edges)} reversed, {len(self.unreviewed)} not yet reviewed"
        )


def apply_reviews(
    candidate: CandidateGraph,
    reviews: Iterable[EdgeReview],
    reviewer: str,
) -> ValidatedGraph:
    """Build the graph this reviewer's verdicts imply.

    Unreviewed edges are kept and reported separately rather than silently accepted or
    dropped. Either default would put the reviewer's name on a judgement they did not make.

    A reversal can reintroduce a cycle the candidate had none of, so the result is validated
    as a DAG on construction like any other graph here, and a reversal that breaks acyclicity
    surfaces as `CyclicPrerequisiteError` rather than as a graph the tracer cannot walk.
    """
    verdicts = {review.pair: review.verdict for review in reviews if review.reviewer == reviewer}

    accepted: list[PrerequisiteEdge] = []
    rejected: list[PrerequisiteEdge] = []
    reversed_edges: list[PrerequisiteEdge] = []
    unreviewed: list[PrerequisiteEdge] = []
    surviving: list[PrerequisiteEdge] = []

    for edge in candidate.graph.edges:
        verdict = verdicts.get((edge.prerequisite, edge.dependent))
        if verdict is Verdict.REJECT:
            rejected.append(edge)
            continue
        if verdict is Verdict.REVERSE:
            flipped = PrerequisiteEdge(prerequisite=edge.dependent, dependent=edge.prerequisite)
            reversed_edges.append(edge)
            surviving.append(flipped)
            continue
        if verdict is Verdict.ACCEPT:
            accepted.append(edge)
        else:
            unreviewed.append(edge)
        surviving.append(edge)

    return ValidatedGraph(
        reviewer=reviewer,
        graph=PrerequisiteGraph(
            components=candidate.concepts.concepts,
            edges=surviving,
        ),
        accepted=tuple(accepted),
        rejected=tuple(rejected),
        reversed_edges=tuple(reversed_edges),
        unreviewed=tuple(unreviewed),
    )


def reviewers_of(reviews: Sequence[EdgeReview]) -> tuple[str, ...]:
    return tuple(sorted({review.reviewer for review in reviews}))
