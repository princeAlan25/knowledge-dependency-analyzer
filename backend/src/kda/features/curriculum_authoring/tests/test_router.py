"""The review surface, exercised without a database.

The repository is a Protocol, so the routes can be tested against an in-memory stand-in. What
is under test here is what a lecturer's browser receives and what their verdict does, not
persistence, which has its own tests.
"""

from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from kda.domain import KnowledgeComponentId, Probability
from kda.features.curriculum_authoring.errors import UnknownSubDomainError
from kda.features.curriculum_authoring.proposals import (
    ConceptList,
    EdgeProposal,
    ProposalProvenance,
    Relation,
)
from kda.features.curriculum_authoring.refinement import RemovalReason, RemovedEdge
from kda.features.curriculum_authoring.repository import CurriculumRepository
from kda.features.curriculum_authoring.review import EdgeReview, Verdict
from kda.features.curriculum_authoring.router import build_router

WHEN = datetime(2026, 8, 2, tzinfo=UTC)
PROVENANCE = ProposalProvenance(
    model="synthetic-example",
    prompt_version="v1",
    temperature=0.0,
    seed=None,
    requested_at=WHEN,
    raw_response='{"relation": "prerequisite", "confidence": 0.9}',
)


def kc(name: str) -> KnowledgeComponentId:
    return KnowledgeComponentId(name)


def proposal(prerequisite: str, dependent: str, confidence: float = 0.9) -> EdgeProposal:
    return EdgeProposal(
        prerequisite=kc(prerequisite),
        dependent=kc(dependent),
        relation=Relation.PREREQUISITE,
        confidence=Probability(confidence),
        provenance=PROVENANCE,
    )


class StubRepository:
    """Everything the routes need, held in memory."""

    def __init__(self, *, empty: bool = False) -> None:
        self.empty = empty
        self.reviews: list[EdgeReview] = []
        self.edges = (proposal("a", "b"), proposal("b", "c"))
        self.removed = (
            RemovedEdge(
                proposal=proposal("c", "a", confidence=0.3),
                reason=RemovalReason.CYCLE_BROKEN,
                detail="weakest edge on cycle a -> b -> c",
            ),
        )

    def store_candidate(self, candidate: object, display_names: dict[str, str]) -> None:
        del candidate, display_names

    def load_concepts(self, sub_domain: str) -> ConceptList | None:
        if self.empty:
            return None
        return ConceptList(
            sub_domain=sub_domain,
            source="a syllabus section, for tests only",
            concepts=(kc("a"), kc("b"), kc("c")),
        )

    def load_candidate_edges(self, sub_domain: str) -> tuple[EdgeProposal, ...]:
        del sub_domain
        return self.edges

    def load_removed_edges(self, sub_domain: str) -> tuple[RemovedEdge, ...]:
        del sub_domain
        return self.removed

    def display_names(self, sub_domain: str) -> dict[str, str]:
        del sub_domain
        return {"a": "concept A", "b": "concept B", "c": "concept C"}

    def record_review(self, sub_domain: str, review: EdgeReview) -> None:
        del sub_domain
        self.reviews = [r for r in self.reviews if not _same_slot(r, review)]
        self.reviews.append(review)

    def load_reviews(self, sub_domain: str) -> tuple[EdgeReview, ...]:
        del sub_domain
        return tuple(self.reviews)


def _same_slot(left: EdgeReview, right: EdgeReview) -> bool:
    return left.reviewer == right.reviewer and left.pair == right.pair


def client_for(repository: StubRepository) -> TestClient:
    # A generator, as the real provider is: it yields the repository and would close its
    # session afterwards. Matching that here keeps the test exercising the same wiring.
    def provider() -> Iterator[CurriculumRepository]:
        yield repository

    # No error handlers: mapping a domain error to a status code is the composition root's
    # job, and importing kda.api here would invert the layering ADR-0001 sets out. The slice
    # asserts that the route raises; api/tests asserts what that becomes over HTTP.
    app = FastAPI()
    app.include_router(build_router(provider), prefix="/api/v1")
    return TestClient(app)


@pytest.fixture
def repository() -> StubRepository:
    return StubRepository()


@pytest.fixture
def client(repository: StubRepository) -> TestClient:
    return client_for(repository)


def review_body(verdict: str, note: str = "") -> dict[str, str]:
    return {
        "reviewer": "dr_uwase",
        "prerequisite_id": "a",
        "dependent_id": "b",
        "verdict": verdict,
        "note": note,
    }


class TestCandidate:
    def test_the_candidate_carries_its_syllabus_citation(self, client: TestClient) -> None:
        body = client.get("/api/v1/curriculum/fractions").json()

        assert body["source"] == "a syllabus section, for tests only"

    def test_concepts_are_sent_with_the_names_a_human_wrote(self, client: TestClient) -> None:
        body = client.get("/api/v1/curriculum/fractions").json()

        assert body["concepts"][0] == {"concept_id": "a", "display_name": "concept A"}

    def test_each_edge_carries_what_produced_it(self, client: TestClient) -> None:
        """A lecturer judging a proposal is entitled to see what actually said it."""
        edge = client.get("/api/v1/curriculum/fractions").json()["edges"][0]

        assert edge["confidence"] == pytest.approx(0.9)
        assert edge["provenance"]["model"] == "synthetic-example"
        assert "prerequisite" in edge["provenance"]["raw_response"]

    def test_removed_edges_are_shown_rather_than_hidden(self, client: TestClient) -> None:
        """Otherwise the lecturer reviews the pipeline's tidying, not the model."""
        removed = client.get("/api/v1/curriculum/fractions").json()["removed"]

        assert len(removed) == 1
        assert removed[0]["reason"] == "cycle_broken"
        assert "weakest edge" in removed[0]["detail"]

    def test_an_unimported_sub_domain_is_refused_by_name(self) -> None:
        """What that becomes over HTTP is asserted in api/tests, which owns the mapping."""
        client = client_for(StubRepository(empty=True))

        with pytest.raises(UnknownSubDomainError, match="nothing"):
            client.get("/api/v1/curriculum/nothing")


class TestRecordingReviews:
    def test_a_verdict_comes_back_as_recorded(self, client: TestClient) -> None:
        body = client.put("/api/v1/curriculum/fractions/reviews", json=review_body("accept")).json()

        assert body["verdict"] == "accept"
        assert body["reviewer"] == "dr_uwase"

    def test_a_reviewer_changing_their_mind_leaves_one_verdict(
        self, client: TestClient, repository: StubRepository
    ) -> None:
        client.put("/api/v1/curriculum/fractions/reviews", json=review_body("accept"))
        client.put("/api/v1/curriculum/fractions/reviews", json=review_body("reverse"))

        assert len(repository.reviews) == 1
        assert repository.reviews[0].verdict is Verdict.REVERSE

    def test_a_note_is_kept(self, client: TestClient, repository: StubRepository) -> None:
        client.put(
            "/api/v1/curriculum/fractions/reviews",
            json=review_body("reject", note="these are taught side by side"),
        )

        assert repository.reviews[0].note == "these are taught side by side"

    def test_an_unknown_verdict_is_refused(self, client: TestClient) -> None:
        response = client.put("/api/v1/curriculum/fractions/reviews", json=review_body("maybe"))

        assert response.status_code == 422

    def test_reviews_can_be_read_back(self, client: TestClient) -> None:
        client.put("/api/v1/curriculum/fractions/reviews", json=review_body("accept"))

        body = client.get("/api/v1/curriculum/fractions/reviews").json()

        assert [entry["verdict"] for entry in body] == ["accept"]


class TestAgreement:
    def test_nothing_reviewed_yields_no_statistics_and_says_why(self, client: TestClient) -> None:
        body = client.get("/api/v1/curriculum/fractions/agreement").json()

        assert body["model_expert"] == []
        assert body["inter_rater"] == []
        assert "nothing has been reviewed" in body["inter_rater_note"].lower()

    def test_one_reviewer_gets_model_expert_agreement_only(self, client: TestClient) -> None:
        """Inter-rater agreement needs two experts, and is absent rather than zero."""
        client.put("/api/v1/curriculum/fractions/reviews", json=review_body("accept"))

        body = client.get("/api/v1/curriculum/fractions/agreement").json()

        assert body["model_expert"][0]["reviewer"] == "dr_uwase"
        assert body["model_expert"][0]["acceptance_rate"] == pytest.approx(1.0)
        assert body["inter_rater"] == []
        assert "one reviewer only" in body["inter_rater_note"]

    def test_two_reviewers_get_a_kappa(self, client: TestClient) -> None:
        client.put("/api/v1/curriculum/fractions/reviews", json=review_body("accept"))
        client.put(
            "/api/v1/curriculum/fractions/reviews",
            json={**review_body("accept"), "reviewer": "mr_habimana"},
        )

        body = client.get("/api/v1/curriculum/fractions/agreement").json()

        assert len(body["inter_rater"]) == 1
        assert body["inter_rater"][0]["compared"] == 1
        assert body["inter_rater_note"] is None

    def test_reversals_are_reported_apart_from_rejections(self, client: TestClient) -> None:
        client.put("/api/v1/curriculum/fractions/reviews", json=review_body("reverse"))

        result = client.get("/api/v1/curriculum/fractions/agreement").json()["model_expert"][0]

        assert result["reversed_count"] == 1
        assert result["rejected"] == 0
        assert result["direction_error_rate"] == pytest.approx(1.0)

    def test_coverage_shows_how_much_of_the_candidate_was_judged(self, client: TestClient) -> None:
        client.put("/api/v1/curriculum/fractions/reviews", json=review_body("accept"))

        result = client.get("/api/v1/curriculum/fractions/agreement").json()["model_expert"][0]

        assert result["proposed"] == 2
        assert result["coverage"] == pytest.approx(0.5)
