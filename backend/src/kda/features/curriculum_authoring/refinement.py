"""Turning a bag of pairwise answers into a candidate DAG.

A model asked about every ordered pair independently has no obligation to be consistent, and
on this task it will not be. Three things can go wrong, and each is handled explicitly rather
than absorbed:

  - it can assert both directions of the same pair,
  - it can assert a chain that closes into a cycle,
  - it can assert a relation already implied by others.

Every edge removed here is recorded with the reason. That log is not diagnostics: the expert
review that follows is the thesis evidence, and a lecturer judging a candidate graph has to be
able to see what the model actually said before this stage tidied it.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import Enum

import networkx as nx

from kda.domain import KnowledgeComponentId
from kda.features.curriculum_authoring.proposals import (
    ConceptList,
    EdgeProposal,
    ProposalSet,
)
from kda.features.knowledge_graph import PrerequisiteEdge, PrerequisiteGraph


class RemovalReason(Enum):
    CONTRADICTED = "contradicted"
    """Both directions were asserted and the weaker one lost."""

    IRRECONCILABLE = "irreconcilable"
    """Both directions were asserted with equal confidence, so neither was kept."""

    CYCLE_BROKEN = "cycle_broken"
    """Removed to make the graph acyclic, being the weakest edge on a cycle."""


@dataclass(frozen=True, slots=True)
class RemovedEdge:
    """An edge refinement cut, carrying the proposal it cut.

    The whole proposal rather than just its endpoints: a lecturer looking at what was removed
    needs the model's confidence and its raw answer as much as for an edge that survived, and
    without them a removal could not be stored or audited.
    """

    proposal: EdgeProposal
    reason: RemovalReason
    detail: str

    @property
    def prerequisite(self) -> KnowledgeComponentId:
        return self.proposal.prerequisite

    @property
    def dependent(self) -> KnowledgeComponentId:
        return self.proposal.dependent

    def render(self) -> str:
        return f"{self.prerequisite} -> {self.dependent} [{self.reason.value}] {self.detail}"


@dataclass(frozen=True, slots=True)
class CandidateGraph:
    """What the model proposed, made acyclic, with the record of what that cost."""

    concepts: ConceptList
    graph: PrerequisiteGraph
    kept: tuple[EdgeProposal, ...]
    removed: tuple[RemovedEdge, ...]

    @property
    def contradictions(self) -> int:
        return sum(
            1
            for edge in self.removed
            if edge.reason in {RemovalReason.CONTRADICTED, RemovalReason.IRRECONCILABLE}
        )

    @property
    def cycles_broken(self) -> int:
        return sum(1 for edge in self.removed if edge.reason is RemovalReason.CYCLE_BROKEN)

    def render(self) -> str:
        statistics = self.graph.statistics()
        return (
            f"{self.concepts.sub_domain}: {statistics.render()} "
            f"kept={len(self.kept)} removed={len(self.removed)} "
            f"contradictions={self.contradictions} cycles_broken={self.cycles_broken}"
        )


def refine(proposals: ProposalSet) -> CandidateGraph:
    """Resolve contradictions, then break cycles, then validate as a DAG."""
    asserted = _deduplicate(proposals.asserted)
    surviving, removed = _resolve_contradictions(asserted)
    surviving, cycle_removals = _break_cycles(proposals.concepts, surviving)

    graph = PrerequisiteGraph(
        components=proposals.concepts.concepts,
        edges=[
            PrerequisiteEdge(prerequisite=p.prerequisite, dependent=p.dependent) for p in surviving
        ],
    )
    return CandidateGraph(
        concepts=proposals.concepts,
        graph=graph,
        kept=tuple(surviving),
        removed=(*removed, *cycle_removals),
    )


def _deduplicate(proposals: Iterable[EdgeProposal]) -> list[EdgeProposal]:
    """One answer per ordered pair, the most confident winning.

    Repeats only arise from a resumed or re-run generation. Keeping the most confident rather
    than the last makes the outcome independent of the order the run happened to complete in.
    """
    best: dict[tuple[KnowledgeComponentId, KnowledgeComponentId], EdgeProposal] = {}
    for proposal in proposals:
        existing = best.get(proposal.pair)
        if existing is None or proposal.confidence.value > existing.confidence.value:
            best[proposal.pair] = proposal
    return [best[pair] for pair in sorted(best)]


def _resolve_contradictions(
    proposals: Sequence[EdgeProposal],
) -> tuple[list[EdgeProposal], list[RemovedEdge]]:
    """Both directions asserted cannot both hold. The weaker claim loses; a tie loses both.

    Dropping both on a tie rather than breaking it arbitrarily is the honest reading: the model
    has said a precedes b and b precedes a with equal conviction, which establishes nothing.
    Inventing a winner would put an edge in the candidate graph that no answer supports, and
    the lecturer reviewing it would have no way to tell.
    """
    by_pair = {proposal.pair: proposal for proposal in proposals}
    surviving: list[EdgeProposal] = []
    removed: list[RemovedEdge] = []
    handled: set[tuple[KnowledgeComponentId, KnowledgeComponentId]] = set()

    for proposal in proposals:
        if proposal.unordered_pair in handled:
            continue
        opposite = by_pair.get((proposal.dependent, proposal.prerequisite))
        if opposite is None:
            surviving.append(proposal)
            continue

        handled.add(proposal.unordered_pair)
        if proposal.confidence.value == opposite.confidence.value:
            detail = f"both directions asserted at {proposal.confidence}"
            removed.append(_removal(proposal, RemovalReason.IRRECONCILABLE, detail))
            removed.append(_removal(opposite, RemovalReason.IRRECONCILABLE, detail))
            continue

        winner, loser = (
            (proposal, opposite)
            if proposal.confidence.value > opposite.confidence.value
            else (opposite, proposal)
        )
        surviving.append(winner)
        removed.append(
            _removal(
                loser,
                RemovalReason.CONTRADICTED,
                f"opposite direction asserted at {winner.confidence}",
            )
        )

    return sorted(surviving, key=lambda p: p.pair), removed


def _break_cycles(
    concepts: ConceptList, proposals: Sequence[EdgeProposal]
) -> tuple[list[EdgeProposal], list[RemovedEdge]]:
    """Remove the weakest edge on each cycle until none remain.

    Weakest rather than newest or arbitrary: confidence is the only ranking the proposals
    carry, so it is the only non-arbitrary basis for choosing. Ties break on the concept names
    so a re-run removes the same edge, which matters because the lecturer reviews the result.

    A prerequisite relation that is genuinely cyclic is incoherent - the learner could never
    start - so something has to go. Recording what went, and why, is what keeps that
    defensible.
    """
    surviving = {proposal.pair: proposal for proposal in proposals}
    removed: list[RemovedEdge] = []

    while True:
        graph: nx.DiGraph[KnowledgeComponentId] = nx.DiGraph()
        graph.add_nodes_from(sorted(concepts.concepts))
        graph.add_edges_from(sorted(surviving))
        try:
            cycle = nx.find_cycle(graph, orientation="original")
        except nx.NetworkXNoCycle:
            break

        on_cycle = [surviving[(source, target)] for source, target, _ in cycle]
        weakest = min(on_cycle, key=lambda p: (p.confidence.value, p.prerequisite, p.dependent))
        rendered = " -> ".join(str(source) for source, _, _ in cycle)
        removed.append(
            _removal(
                weakest,
                RemovalReason.CYCLE_BROKEN,
                f"weakest edge on cycle {rendered}",
            )
        )
        del surviving[weakest.pair]

    return [surviving[pair] for pair in sorted(surviving)], removed


def _removal(proposal: EdgeProposal, reason: RemovalReason, detail: str) -> RemovedEdge:
    return RemovedEdge(proposal=proposal, reason=reason, detail=detail)
