"""Candidate prerequisite relations and where each one came from.

The thesis claim is that an LLM can bootstrap a prerequisite graph that human experts then
validate, and that the validation data is the evidence. That makes provenance part of the
result rather than housekeeping: a proposal whose model, prompt and response cannot be named
is not evidence of anything, and an expert's verdict on it means nothing without knowing what
they were shown.

Nothing here calls a model. `EdgeProposer` is the seam a live adapter plugs into later; every
stage after it works on proposals regardless of who produced them, which is also what lets the
whole pipeline be tested without a network.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Protocol

from kda.domain import KnowledgeComponentId, Probability
from kda.features.curriculum_authoring.errors import (
    EmptyConceptListError,
    SelfPrerequisiteError,
    UnknownConceptError,
)


class Relation(Enum):
    """What a proposer says about an ordered pair of concepts."""

    PREREQUISITE = "prerequisite"
    """The first concept must be mastered before the second."""

    UNRELATED = "unrelated"
    """Neither presupposes the other. Recorded rather than dropped: a pair the model was
    asked about and declined is evidence about the model, and silently discarding it would
    make the acceptance rate look better than it is."""


@dataclass(frozen=True, slots=True)
class ConceptList:
    """The concepts of one sub-domain, and where they were taken from.

    `source` is a citation, not a filename: whoever reads the results has to be able to find
    the syllabus section these came from. Nothing in this repository invents curriculum
    content, so an empty list is an error rather than an empty study.
    """

    sub_domain: str
    source: str
    concepts: tuple[KnowledgeComponentId, ...]

    def __post_init__(self) -> None:
        if not self.concepts:
            raise EmptyConceptListError(self.source)

    def __contains__(self, concept: KnowledgeComponentId) -> bool:
        return concept in set(self.concepts)

    def __len__(self) -> int:
        return len(self.concepts)

    def ordered_pairs(self) -> tuple[tuple[KnowledgeComponentId, KnowledgeComponentId], ...]:
        """Every ordered pair, which is what "pairwise" means here.

        Ordered rather than unordered, because prerequisite is asymmetric and asking about
        (a, b) is a different question from asking about (b, a). Asking both is what lets a
        contradiction be detected rather than assumed away; see `refinement.py`.

        This is n(n-1) questions, so a sub-domain of 30 concepts costs 870 calls. That cost is
        the reason the charter scopes this to one narrow sub-domain.
        """
        ordered = sorted(self.concepts)
        return tuple(
            (earlier, later) for earlier in ordered for later in ordered if earlier != later
        )


@dataclass(frozen=True, slots=True)
class ProposalProvenance:
    """Everything needed to reproduce or audit one proposal."""

    model: str
    prompt_version: str
    temperature: float
    seed: int | None
    requested_at: datetime
    raw_response: str

    def render(self) -> str:
        return f"{self.model} prompt={self.prompt_version} temp={self.temperature}"


@dataclass(frozen=True, slots=True)
class EdgeProposal:
    """One answer about one ordered pair."""

    prerequisite: KnowledgeComponentId
    dependent: KnowledgeComponentId
    relation: Relation
    confidence: Probability
    provenance: ProposalProvenance

    def __post_init__(self) -> None:
        if self.prerequisite == self.dependent:
            raise SelfPrerequisiteError(self.prerequisite)

    @property
    def pair(self) -> tuple[KnowledgeComponentId, KnowledgeComponentId]:
        return (self.prerequisite, self.dependent)

    @property
    def unordered_pair(self) -> tuple[KnowledgeComponentId, KnowledgeComponentId]:
        """The pair with direction discarded, for detecting contradictions."""
        return tuple(sorted((self.prerequisite, self.dependent)))  # type: ignore[return-value]

    def render(self) -> str:
        arrow = "->" if self.relation is Relation.PREREQUISITE else "--"
        return f"{self.prerequisite} {arrow} {self.dependent} ({self.confidence})"


@dataclass(frozen=True, slots=True)
class ProposalSet:
    """Every answer for one sub-domain, validated against its concept list."""

    concepts: ConceptList
    proposals: tuple[EdgeProposal, ...] = field(default=())

    def __post_init__(self) -> None:
        for proposal in self.proposals:
            for concept in proposal.pair:
                if concept not in self.concepts:
                    raise UnknownConceptError(concept, self.concepts.sub_domain)

    @property
    def asserted(self) -> tuple[EdgeProposal, ...]:
        """Only the pairs claimed to be prerequisite relations."""
        return tuple(p for p in self.proposals if p.relation is Relation.PREREQUISITE)

    @property
    def coverage(self) -> float:
        """Proportion of the ordered pairs that were actually answered.

        Below 1.0 means the run is incomplete, and any rate computed from it describes the
        part that was asked rather than the sub-domain.
        """
        possible = len(self.concepts.ordered_pairs())
        if possible == 0:
            return 0.0
        return len({p.pair for p in self.proposals}) / possible

    def render(self) -> str:
        return (
            f"{self.concepts.sub_domain}: {len(self.proposals)} answer(s) over "
            f"{len(self.concepts)} concept(s), {len(self.asserted)} asserted, "
            f"coverage {self.coverage:.3f}"
        )


class EdgeProposer(Protocol):
    """Produces an answer for each ordered pair it is given.

    The seam a live model plugs into. It takes pairs rather than a concept list so a run can
    be resumed or sampled without the proposer knowing why, and returns proposals rather than
    a graph so that deduplication, contradiction handling and cycle breaking stay in one place
    and remain testable without a model.
    """

    def propose(
        self, pairs: Sequence[tuple[KnowledgeComponentId, KnowledgeComponentId]]
    ) -> Iterable[EdgeProposal]: ...


def proposals_by_pair(
    proposals: Iterable[EdgeProposal],
) -> Mapping[tuple[KnowledgeComponentId, KnowledgeComponentId], EdgeProposal]:
    """Last answer wins for a repeated pair, which only a resumed run should produce."""
    return {proposal.pair: proposal for proposal in proposals}
