from datetime import UTC, datetime

import pytest

from kda.domain import KnowledgeComponentId, Probability
from kda.features.curriculum_authoring.errors import (
    SelfPrerequisiteError,
    UnknownConceptError,
)
from kda.features.curriculum_authoring.proposals import (
    ConceptList,
    EdgeProposal,
    ProposalProvenance,
    ProposalSet,
    Relation,
)
from kda.features.curriculum_authoring.refinement import RemovalReason, refine

WHEN = datetime(2026, 8, 2, tzinfo=UTC)
PROVENANCE = ProposalProvenance(
    model="recorded",
    prompt_version="v1",
    temperature=0.0,
    seed=1,
    requested_at=WHEN,
    raw_response="{}",
)


def kc(name: str) -> KnowledgeComponentId:
    return KnowledgeComponentId(name)


def concepts(*names: str) -> ConceptList:
    return ConceptList(
        sub_domain="fractions",
        source="a syllabus section, for tests only",
        concepts=tuple(kc(name) for name in names),
    )


def proposal(
    prerequisite: str,
    dependent: str,
    confidence: float = 0.8,
    relation: Relation = Relation.PREREQUISITE,
) -> EdgeProposal:
    return EdgeProposal(
        prerequisite=kc(prerequisite),
        dependent=kc(dependent),
        relation=relation,
        confidence=Probability(confidence),
        provenance=PROVENANCE,
    )


class TestValidation:
    def test_a_concept_outside_the_list_is_refused(self) -> None:
        with pytest.raises(UnknownConceptError):
            ProposalSet(concepts("a", "b"), (proposal("a", "elsewhere"),))

    def test_a_concept_cannot_be_its_own_prerequisite(self) -> None:
        with pytest.raises(SelfPrerequisiteError):
            proposal("a", "a")


class TestRefinement:
    def test_a_clean_chain_survives_intact(self) -> None:
        candidate = refine(
            ProposalSet(concepts("a", "b", "c"), (proposal("a", "b"), proposal("b", "c")))
        )

        assert len(candidate.graph.edges) == 2
        assert candidate.removed == ()

    def test_unrelated_answers_never_become_edges(self) -> None:
        """A pair the model declined is kept as evidence but is not a relation."""
        candidate = refine(
            ProposalSet(
                concepts("a", "b"),
                (proposal("a", "b", relation=Relation.UNRELATED),),
            )
        )

        assert candidate.graph.edges == ()

    def test_the_weaker_direction_loses_a_contradiction(self) -> None:
        candidate = refine(
            ProposalSet(
                concepts("a", "b"),
                (proposal("a", "b", confidence=0.9), proposal("b", "a", confidence=0.4)),
            )
        )

        assert len(candidate.graph.edges) == 1
        assert candidate.graph.edges[0].prerequisite == kc("a")
        assert candidate.contradictions == 1

    def test_an_evenly_matched_contradiction_loses_both_directions(self) -> None:
        """The model has said each precedes the other with equal conviction.

        Establishing nothing is the honest reading; inventing a winner would put an edge in
        front of a lecturer that no answer supports.
        """
        candidate = refine(
            ProposalSet(
                concepts("a", "b"),
                (proposal("a", "b", confidence=0.7), proposal("b", "a", confidence=0.7)),
            )
        )

        assert candidate.graph.edges == ()
        assert candidate.contradictions == 2
        assert all(r.reason is RemovalReason.IRRECONCILABLE for r in candidate.removed)

    def test_a_cycle_is_broken_at_its_weakest_edge(self) -> None:
        candidate = refine(
            ProposalSet(
                concepts("a", "b", "c"),
                (
                    proposal("a", "b", confidence=0.9),
                    proposal("b", "c", confidence=0.8),
                    proposal("c", "a", confidence=0.3),
                ),
            )
        )

        assert candidate.cycles_broken == 1
        removed = candidate.removed[0]
        assert (removed.prerequisite, removed.dependent) == (kc("c"), kc("a"))

    def test_the_result_is_always_acyclic(self) -> None:
        candidate = refine(
            ProposalSet(
                concepts("a", "b", "c", "d"),
                (
                    proposal("a", "b", confidence=0.9),
                    proposal("b", "c", confidence=0.8),
                    proposal("c", "d", confidence=0.7),
                    proposal("d", "a", confidence=0.6),
                    proposal("c", "a", confidence=0.5),
                ),
            )
        )

        # Constructing PrerequisiteGraph would have raised had it not been.
        assert candidate.graph.statistics().component_count == 4

    def test_every_removal_says_why(self) -> None:
        candidate = refine(
            ProposalSet(
                concepts("a", "b", "c"),
                (
                    proposal("a", "b", confidence=0.9),
                    proposal("b", "c", confidence=0.8),
                    proposal("c", "a", confidence=0.3),
                ),
            )
        )

        assert all(removal.detail for removal in candidate.removed)
        assert "cycle" in candidate.removed[0].render()

    def test_a_repeated_pair_keeps_the_most_confident_answer(self) -> None:
        """Repeats only arise from a resumed run, and must not depend on completion order."""
        candidate = refine(
            ProposalSet(
                concepts("a", "b"),
                (proposal("a", "b", confidence=0.4), proposal("a", "b", confidence=0.95)),
            )
        )

        assert len(candidate.kept) == 1
        assert candidate.kept[0].confidence.value == pytest.approx(0.95)

    def test_refinement_is_deterministic(self) -> None:
        proposals = (
            proposal("a", "b", confidence=0.5),
            proposal("b", "c", confidence=0.5),
            proposal("c", "a", confidence=0.5),
        )
        first = refine(ProposalSet(concepts("a", "b", "c"), proposals))
        second = refine(ProposalSet(concepts("a", "b", "c"), tuple(reversed(proposals))))

        assert first.graph.edges == second.graph.edges
        assert [r.render() for r in first.removed] == [r.render() for r in second.removed]

    def test_concepts_with_no_relations_still_appear_in_the_graph(self) -> None:
        """An isolated concept is a finding about the sub-domain, not something to drop."""
        candidate = refine(ProposalSet(concepts("a", "b", "lonely"), (proposal("a", "b"),)))

        assert kc("lonely") in candidate.graph


class TestCoverage:
    def test_coverage_reports_the_share_of_pairs_actually_answered(self) -> None:
        # Three concepts give six ordered pairs; two were answered.
        answered = ProposalSet(concepts("a", "b", "c"), (proposal("a", "b"), proposal("b", "c")))

        assert answered.coverage == pytest.approx(2 / 6)

    def test_a_full_sweep_reports_complete_coverage(self) -> None:
        pairs = concepts("a", "b").ordered_pairs()
        answered = ProposalSet(
            concepts("a", "b"),
            tuple(proposal(str(p), str(d), relation=Relation.UNRELATED) for p, d in pairs),
        )

        assert answered.coverage == pytest.approx(1.0)

    def test_pairwise_means_both_directions_are_asked(self) -> None:
        pairs = concepts("a", "b").ordered_pairs()

        assert (kc("a"), kc("b")) in pairs
        assert (kc("b"), kc("a")) in pairs
        assert len(pairs) == 2
