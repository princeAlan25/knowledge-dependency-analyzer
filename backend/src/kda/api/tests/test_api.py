import pytest
from fastapi.testclient import TestClient

from kda.api.dependencies import get_graph, get_tracer
from kda.api.main import create_app
from kda.domain import KnowledgeComponentId, Probability
from kda.features.backward_tracing import BackwardTracer, Evidence, MasteryEvidence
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
    app.dependency_overrides[get_tracer] = lambda: tracer
    app.dependency_overrides[get_graph] = lambda: graph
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


def test_the_openapi_document_describes_every_endpoint(client: TestClient) -> None:
    """The charter asks for accurate OpenAPI, so it is asserted rather than assumed."""
    schema = client.get("/openapi.json").json()

    assert "/api/v1/traces" in schema["paths"]
    assert "/api/v1/graph" in schema["paths"]
    assert "/api/v1/graph/components/{component_id}" in schema["paths"]
    operation = schema["paths"]["/api/v1/traces"]["post"]
    assert "404" in operation["responses"]
    assert schema["info"]["title"] == "Knowledge Dependency Analyzer"
