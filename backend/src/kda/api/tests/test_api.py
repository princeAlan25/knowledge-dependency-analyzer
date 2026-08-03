from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from kda.api.dependencies import (
    get_bank_reader,
    get_curriculum_repository,
    get_graph,
    get_tracer_factory,
)
from kda.api.main import create_app
from kda.domain import KnowledgeComponentId, Probability
from kda.features.backward_tracing import BackwardTracer, Evidence, MasteryEvidence
from kda.features.concept_bank import ConceptBankEntry
from kda.features.knowledge_graph import PrerequisiteEdge, PrerequisiteGraph

THRESHOLD = Probability(0.95)


def kc(name: str) -> KnowledgeComponentId:
    return KnowledgeComponentId(name)


class StubMastery:
    def __init__(self, posteriors: dict[str, float]) -> None:
        self._posteriors = posteriors

    def mastery(self, student_id: str, component: KnowledgeComponentId) -> MasteryEvidence:
        del student_id
        return MasteryEvidence(
            posterior=Probability(self._posteriors.get(str(component), 0.99)),
            evidence=Evidence.FITTED,
        )


def banked(component: str, posterior: float) -> ConceptBankEntry:
    return ConceptBankEntry(
        student_id="s1",
        component=kc(component),
        posterior=Probability(posterior),
        mastered=posterior >= THRESHOLD.value,
        probes_served=4,
        evidence=Evidence.FITTED,
        confirmed_at=datetime(2026, 8, 2, tzinfo=UTC),
    )


BANK = {kc("a"): banked("a", 0.42), kc("b"): banked("b", 0.97)}


class EmptyCurriculumRepository:
    """Nothing imported, which is what the 404 mapping below is about."""

    def load_concepts(self, sub_domain: str) -> None:
        del sub_domain
        return None


@pytest.fixture
def client() -> TestClient:
    graph = PrerequisiteGraph(
        components=[kc("a"), kc("b"), kc("c")],
        edges=[
            PrerequisiteEdge(prerequisite=kc("a"), dependent=kc("b")),
            PrerequisiteEdge(prerequisite=kc("b"), dependent=kc("c")),
        ],
    )
    tracer = BackwardTracer(graph, StubMastery({"a": 0.2, "b": 0.3, "c": 0.1}), THRESHOLD)

    app = create_app()
    app.dependency_overrides[get_tracer_factory] = lambda: (lambda _student_id: tracer)
    app.dependency_overrides[get_graph] = lambda: graph
    app.dependency_overrides[get_bank_reader] = lambda: (
        lambda student_id: BANK if student_id == "s1" else {}
    )
    app.dependency_overrides[get_curriculum_repository] = lambda: EmptyCurriculumRepository()
    return TestClient(app)


def test_a_trace_returns_the_gap_and_its_reasoning(client: TestClient) -> None:
    response = client.post("/api/v1/traces", json={"student_id": "s1", "failed_component_id": "c"})

    assert response.status_code == 200
    body = response.json()
    assert body["gap_component_id"] == "a"
    assert body["halt_reason"] == "gap_found"
    assert body["threshold"] == 0.95
    assert body["visited"] == 3
    assert [step["component_id"] for step in body["steps"]] == ["c", "b", "a"]
    assert all(step["evidence"] == "fitted" for step in body["steps"])


def test_a_tracer_is_built_for_the_learner_being_traced() -> None:
    """Per learner, not shared: the priors a trace starts from are that learner's.

    A single cached tracer would run every trace from population priors and report that a
    returning learner knows nothing, contradicting the Concept Bank entries the dashboard
    shows beside it.
    """
    graph = PrerequisiteGraph(components=[kc("a")], edges=[])
    asked_for: list[str] = []

    def factory(student_id: str) -> BackwardTracer:
        asked_for.append(student_id)
        return BackwardTracer(graph, StubMastery({"a": 0.99}), THRESHOLD)

    app = create_app()
    app.dependency_overrides[get_tracer_factory] = lambda: factory
    client = TestClient(app)

    client.post("/api/v1/traces", json={"student_id": "s7", "failed_component_id": "a"})

    assert asked_for == ["s7"]


def test_an_unknown_component_is_a_404_not_a_500(client: TestClient) -> None:
    response = client.post(
        "/api/v1/traces", json={"student_id": "s1", "failed_component_id": "nowhere"}
    )

    assert response.status_code == 404
    assert response.json()["title"] == "unknown_component"


def test_a_malformed_request_is_rejected(client: TestClient) -> None:
    assert client.post("/api/v1/traces", json={"student_id": ""}).status_code == 422


def test_a_trace_reports_how_far_the_evidence_can_be_trusted(client: TestClient) -> None:
    """ADR-0008: every verdict says what it rests on, without the walk changing."""
    body = client.post(
        "/api/v1/traces", json={"student_id": "s1", "failed_component_id": "c"}
    ).json()

    assert body["weak_verdicts"] == 0
    assert body["gap_is_weak"] is False
    assert all(step["discriminability"] == 1.0 for step in body["steps"])
    assert all(step["weak"] is False for step in body["steps"])


def test_the_graph_is_served_whole_with_its_statistics(client: TestClient) -> None:
    response = client.get("/api/v1/graph")

    assert response.status_code == 200
    body = response.json()
    assert body["component_ids"] == ["a", "b", "c"]
    assert body["statistics"]["components"] == 3
    assert body["statistics"]["edges"] == 2
    assert body["statistics"]["max_depth"] == 2
    assert {"prerequisite_id": "a", "dependent_id": "b"} in body["edges"]


def test_a_component_reports_its_prerequisites_and_full_ancestry(client: TestClient) -> None:
    body = client.get("/api/v1/graph/components/c").json()

    assert body["direct_prerequisites"] == ["b"]
    assert body["ancestors"] == ["a", "b"]


def test_a_component_outside_the_graph_is_a_404_not_a_500(client: TestClient) -> None:
    """It would be, without an explicit handler: the error subclasses KnowledgeGraphError."""
    response = client.get("/api/v1/graph/components/nowhere")

    assert response.status_code == 404
    assert response.json()["title"] == "unknown_component"


def test_a_learners_assessed_components_are_returned(client: TestClient) -> None:
    body = client.get("/api/v1/students/s1/mastery").json()

    assert body["student_id"] == "s1"
    assert [entry["component_id"] for entry in body["assessed"]] == ["a", "b"]
    assert body["assessed"][0]["mastered"] is False
    assert body["assessed"][1]["mastered"] is True


def test_unassessed_components_are_omitted_rather_than_given_a_prior(
    client: TestClient,
) -> None:
    """`c` is in the graph and has never been probed, so it must not appear at all.

    Returning it at its population prior would let a dashboard colour the whole graph from
    population averages as though they were this learner's knowledge.
    """
    body = client.get("/api/v1/students/s1/mastery").json()

    assert "c" not in [entry["component_id"] for entry in body["assessed"]]


def test_a_learner_with_no_history_is_empty_not_a_404(client: TestClient) -> None:
    response = client.get("/api/v1/students/never_seen/mastery")

    assert response.status_code == 200
    assert response.json()["assessed"] == []


def test_an_unimported_sub_domain_is_a_404_not_a_500(client: TestClient) -> None:
    """The mapping lives here because that is where domain errors become status codes.

    Without an explicit handler this would be a 500: the error subclasses
    CurriculumAuthoringError, which nothing else catches.
    """
    response = client.get("/api/v1/curriculum/never_imported")

    assert response.status_code == 404
    assert response.json()["title"] == "unknown_sub_domain"


def test_the_openapi_document_describes_every_endpoint(client: TestClient) -> None:
    """The charter asks for accurate OpenAPI, so it is asserted rather than assumed."""
    schema = client.get("/openapi.json").json()

    assert "/api/v1/traces" in schema["paths"]
    assert "/api/v1/graph" in schema["paths"]
    assert "/api/v1/graph/components/{component_id}" in schema["paths"]
    assert "/api/v1/students/{student_id}/mastery" in schema["paths"]
    operation = schema["paths"]["/api/v1/traces"]["post"]
    assert "404" in operation["responses"]
    assert schema["info"]["title"] == "Knowledge Dependency Analyzer"
