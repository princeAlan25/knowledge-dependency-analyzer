from datetime import UTC, datetime

import pytest

from kda.domain import KnowledgeComponentId, Probability
from kda.features.curriculum_authoring.agreement import (
    available_pairings,
    cohens_kappa,
    inter_rater_agreement,
    model_expert_agreement,
)
from kda.features.curriculum_authoring.errors import NoReviewsError, SingleReviewerError
from kda.features.curriculum_authoring.proposals import (
    ConceptList,
    EdgeProposal,
    ProposalProvenance,
    ProposalSet,
    Relation,
)
from kda.features.curriculum_authoring.refinement import CandidateGraph, refine
from kda.features.curriculum_authoring.review import EdgeReview, Verdict, apply_reviews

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


def candidate_of(*edges: tuple[str, str]) -> CandidateGraph:
    names = sorted({name for edge in edges for name in edge})
    return refine(
        ProposalSet(
            ConceptList("fractions", "a syllabus section, for tests only", tuple(map(kc, names))),
            tuple(
                EdgeProposal(
                    prerequisite=kc(a),
                    dependent=kc(b),
                    relation=Relation.PREREQUISITE,
                    confidence=Probability(0.8),
                    provenance=PROVENANCE,
                )
                for a, b in edges
            ),
        )
    )


def review(reviewer: str, a: str, b: str, verdict: Verdict) -> EdgeReview:
    return EdgeReview(
        reviewer=reviewer,
        prerequisite=kc(a),
        dependent=kc(b),
        verdict=verdict,
        reviewed_at=WHEN,
    )


class TestModelExpertAgreement:
    def test_acceptance_rate_is_over_what_was_reviewed(self) -> None:
        candidate = candidate_of(("a", "b"), ("b", "c"), ("c", "d"))
        reviews = [
            review("lecturer", "a", "b", Verdict.ACCEPT),
            review("lecturer", "b", "c", Verdict.ACCEPT),
            review("lecturer", "c", "d", Verdict.REJECT),
        ]

        result = model_expert_agreement(candidate, reviews, "lecturer")

        assert result.reviewed == 3
        assert result.acceptance_rate == pytest.approx(2 / 3)

    def test_reversals_are_counted_apart_from_rejections(self) -> None:
        """A model that finds the right pair and flips it fails differently from one that
        invents a pair, and one rate would hide which is happening."""
        candidate = candidate_of(("a", "b"), ("b", "c"))
        reviews = [
            review("lecturer", "a", "b", Verdict.REVERSE),
            review("lecturer", "b", "c", Verdict.REJECT),
        ]

        result = model_expert_agreement(candidate, reviews, "lecturer")

        assert result.reversed_count == 1
        assert result.rejected == 1
        assert result.direction_error_rate == pytest.approx(1.0)

    def test_direction_error_rate_is_zero_when_nothing_was_related(self) -> None:
        candidate = candidate_of(("a", "b"))
        reviews = [review("lecturer", "a", "b", Verdict.REJECT)]

        result = model_expert_agreement(candidate, reviews, "lecturer")

        assert result.direction_error_rate == 0.0

    def test_coverage_shows_how_much_of_the_candidate_was_judged(self) -> None:
        candidate = candidate_of(("a", "b"), ("b", "c"), ("c", "d"))
        reviews = [review("lecturer", "a", "b", Verdict.ACCEPT)]

        result = model_expert_agreement(candidate, reviews, "lecturer")

        assert result.coverage == pytest.approx(1 / 3)

    def test_a_reviewer_who_reviewed_nothing_is_an_error_not_a_zero(self) -> None:
        candidate = candidate_of(("a", "b"))

        with pytest.raises(NoReviewsError):
            model_expert_agreement(candidate, [], "lecturer")


class TestInterRaterAgreement:
    def test_two_reviewers_agreeing_completely_score_one(self) -> None:
        reviews = [
            review("first", "a", "b", Verdict.ACCEPT),
            review("second", "a", "b", Verdict.ACCEPT),
            review("first", "b", "c", Verdict.REJECT),
            review("second", "b", "c", Verdict.REJECT),
        ]

        result = inter_rater_agreement(reviews, "first", "second")

        assert result.raw_agreement == pytest.approx(1.0)
        assert result.kappa == pytest.approx(1.0)

    def test_only_edges_both_judged_are_compared(self) -> None:
        """Scoring an edge one reviewer never saw would count a disagreement nobody made."""
        reviews = [
            review("first", "a", "b", Verdict.ACCEPT),
            review("second", "a", "b", Verdict.ACCEPT),
            review("first", "b", "c", Verdict.REJECT),
        ]

        assert inter_rater_agreement(reviews, "first", "second").compared == 1

    def test_unanimity_on_one_label_scores_zero_not_one(self) -> None:
        """Both accepting everything says nothing about telling the categories apart.

        Raw agreement is 1.0 and kappa is 0.0, and reporting only the first would be the
        easiest way to overstate this result.
        """
        reviews = [
            review("first", "a", "b", Verdict.ACCEPT),
            review("second", "a", "b", Verdict.ACCEPT),
            review("first", "b", "c", Verdict.ACCEPT),
            review("second", "b", "c", Verdict.ACCEPT),
        ]

        result = inter_rater_agreement(reviews, "first", "second")

        assert result.raw_agreement == pytest.approx(1.0)
        assert result.kappa == 0.0

    def test_total_disagreement_scores_below_zero(self) -> None:
        reviews = [
            review("first", "a", "b", Verdict.ACCEPT),
            review("second", "a", "b", Verdict.REJECT),
            review("first", "b", "c", Verdict.REJECT),
            review("second", "b", "c", Verdict.ACCEPT),
        ]

        assert inter_rater_agreement(reviews, "first", "second").kappa < 0.0

    def test_comparing_a_reviewer_with_themselves_is_refused(self) -> None:
        reviews = [review("first", "a", "b", Verdict.ACCEPT)]

        with pytest.raises(SingleReviewerError):
            inter_rater_agreement(reviews, "first", "first")

    def test_reviewers_with_nothing_in_common_are_an_error(self) -> None:
        reviews = [
            review("first", "a", "b", Verdict.ACCEPT),
            review("second", "b", "c", Verdict.ACCEPT),
        ]

        with pytest.raises(NoReviewsError):
            inter_rater_agreement(reviews, "first", "second")

    def test_pairings_are_offered_so_a_caller_need_not_guess(self) -> None:
        reviews = [
            review("a_lecturer", "a", "b", Verdict.ACCEPT),
            review("b_lecturer", "a", "b", Verdict.ACCEPT),
            review("c_lecturer", "a", "b", Verdict.REJECT),
        ]

        assert available_pairings(reviews) == (
            ("a_lecturer", "b_lecturer"),
            ("a_lecturer", "c_lecturer"),
            ("b_lecturer", "c_lecturer"),
        )

    def test_kappa_needs_something_to_compare(self) -> None:
        with pytest.raises(NoReviewsError):
            cohens_kappa([])


class TestApplyingReviews:
    def test_rejected_edges_leave_the_graph(self) -> None:
        candidate = candidate_of(("a", "b"), ("b", "c"))
        reviews = [review("lecturer", "a", "b", Verdict.REJECT)]

        validated = apply_reviews(candidate, reviews, "lecturer")

        assert len(validated.graph.edges) == 1
        assert len(validated.rejected) == 1

    def test_a_reversal_flips_the_edge_rather_than_dropping_it(self) -> None:
        candidate = candidate_of(("a", "b"))
        reviews = [review("lecturer", "a", "b", Verdict.REVERSE)]

        validated = apply_reviews(candidate, reviews, "lecturer")

        assert validated.graph.edges[0].prerequisite == kc("b")
        assert validated.graph.edges[0].dependent == kc("a")

    def test_unreviewed_edges_are_reported_not_silently_decided(self) -> None:
        candidate = candidate_of(("a", "b"), ("b", "c"))
        reviews = [review("lecturer", "a", "b", Verdict.ACCEPT)]

        validated = apply_reviews(candidate, reviews, "lecturer")

        assert len(validated.unreviewed) == 1
        assert len(validated.accepted) == 1
        assert validated.reviewed == 1

    def test_another_reviewers_verdicts_are_not_applied(self) -> None:
        candidate = candidate_of(("a", "b"))
        reviews = [review("someone_else", "a", "b", Verdict.REJECT)]

        validated = apply_reviews(candidate, reviews, "lecturer")

        assert len(validated.unreviewed) == 1
        assert len(validated.graph.edges) == 1
