from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from kda.features.evaluation_results.router import build_router
from kda.features.evaluation_results.tests.test_service import gap, predictive, write


def client_for(results_dir: Path) -> TestClient:
    app = FastAPI()
    app.include_router(build_router(lambda: results_dir), prefix="/api/v1")
    return TestClient(app)


def test_studies_are_served_with_their_provenance(tmp_path: Path) -> None:
    write(tmp_path, "predictive_accuracy_a.json", predictive())

    body = client_for(tmp_path).get("/api/v1/evaluation/studies").json()

    provenance = body["predictive_accuracy"][0]["provenance"]
    assert provenance["commit"] == "abc1234"
    assert provenance["seed"] == 20260801
    assert provenance["artifact"] == "predictive_accuracy_a.json"
    assert provenance["dataset"]["problem_log_sha256"] == "a7c9"


def test_an_empty_results_directory_is_200_not_404(tmp_path: Path) -> None:
    """Nothing measured is a state the screen renders, not an error it reports."""
    response = client_for(tmp_path).get("/api/v1/evaluation/studies")

    assert response.status_code == 200
    assert response.json()["predictive_accuracy"] == []


def test_the_artifact_name_is_served_without_the_directory_it_sits_in(tmp_path: Path) -> None:
    """The filename identifies the run; the path would leak the server's filesystem layout."""
    write(tmp_path, "gap_localisation_a.json", gap())

    body = client_for(tmp_path).get("/api/v1/evaluation/studies").json()

    assert body["gap_localisation"][0]["provenance"]["artifact"] == "gap_localisation_a.json"
