import json
from pathlib import Path
from typing import Any

import pytest

from kda.features.evaluation_results.service import collect

DATASET = {
    "name": "junyi_2015_chang",
    "rows": 25925992,
    "problem_log_sha256": "a7c9",
    "reduced_parquet_sha256": "67f7",
    "reduced_by_commit": "2a76e12",
}


def predictive(**overrides: object) -> dict[str, Any]:
    body: dict[str, Any] = {
        "study": "predictive_accuracy",
        "started_utc": "20260730T115119Z",
        "finished_utc": "20260730T121500Z",
        "duration_seconds": 1428.0,
        "commit": "abc1234",
        "seed": 20260801,
        "partial": False,
        "dataset": DATASET,
        "metrics": {
            "weighted_component_auc": 0.6644,
            "mean_component_auc": 0.7093,
            "median_component_auc": 0.7096,
            "pooled_auc": 0.7830,
            "rmse": 0.3382,
            "components_scored": 527,
            "components_skipped": 0,
            "predictions": 5143255,
        },
        "preprocessing": {
            "split_unit": "student",
            "heldout_fraction": 0.2,
            "minimum_students": 50,
            "minimum_sequence": 15,
            "num_fits": 5,
            "components_in_log": 722,
            "components_fittable": 527,
            "components_targeted": 527,
        },
        "per_component": [
            {
                "component": "absolute_value",
                "auc": 0.68,
                "rmse": 0.21,
                "predictions": 23538,
                "test_students": 1341,
                "train_students": 5363,
                "parameters": {
                    "guesses": 0.4637,
                    "slips": 0.0301,
                    "prior": 0.7256,
                    "learns": 0.3974,
                },
            }
        ],
    }
    body.update(overrides)
    return body


def gap(**overrides: object) -> dict[str, Any]:
    body: dict[str, Any] = {
        "study": "gap_localisation",
        "started_utc": "20260802T095712Z",
        "finished_utc": "20260802T101500Z",
        "duration_seconds": 640.0,
        "commit": "def5678",
        "seed": 20260801,
        "dataset": DATASET,
        "configuration": {
            "learners_requested": 200,
            "learners_simulated": 200,
            "thresholds": [0.95],
            "budgets": [20],
            "reference_threshold": 0.95,
            "probes_per_component": 15,
            "responses_per_component": 15,
            "minimum_estimable_ancestors": 3,
            "components_in_graph": 835,
            "edges_in_graph": 978,
            "candidate_failed_components": 681,
            "parameters_fitted": 527,
            "parameters_pooled": 308,
        },
        "per_threshold": [
            {
                "threshold": 0.95,
                "per_budget": [
                    {
                        "budget": 20,
                        "trials": 200,
                        "exact": 2,
                        "exact_rate": 0.01,
                        "exact_rate_low": 0.0027,
                        "exact_rate_high": 0.0357,
                        "mean_probes": 4.3,
                        "median_probes": 5.0,
                        "mean_visited": 8.315,
                        "budget_exhausted": 150,
                        "fitted_trials": 154,
                        "fitted_exact": 1,
                        "pooled_trials": 46,
                        "pooled_exact": 1,
                    }
                ],
            }
        ],
    }
    body.update(overrides)
    return body


def write(directory: Path, name: str, body: object) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / name).write_text(json.dumps(body), encoding="utf-8")


def test_a_directory_that_does_not_exist_reports_every_study_unmeasured(tmp_path: Path) -> None:
    """A clean checkout has run nothing, and the screen has to say so rather than fail."""
    response = collect(tmp_path / "absent")

    assert response.predictive_accuracy == []
    assert response.gap_localisation == []
    assert {entry.study for entry in response.not_measured} == {
        "predictive_accuracy",
        "gap_localisation",
        "usability",
    }


def test_usability_is_named_as_unmeasured_rather_than_omitted(tmp_path: Path) -> None:
    """Two studies of three on a page reads as though the third does not exist."""
    write(tmp_path, "predictive_accuracy_a.json", predictive())
    write(tmp_path, "gap_localisation_a.json", gap())

    response = collect(tmp_path)

    assert [entry.study for entry in response.not_measured] == ["usability"]
    assert "5 to 8 consented participants" in response.not_measured[0].reason


def test_metrics_are_served_exactly_as_recorded(tmp_path: Path) -> None:
    write(tmp_path, "predictive_accuracy_a.json", predictive())

    metrics = collect(tmp_path).predictive_accuracy[0].metrics

    assert metrics.weighted_component_auc == 0.6644
    assert metrics.pooled_auc == 0.7830
    assert metrics.predictions == 5143255


def test_every_run_of_a_study_is_kept_not_just_the_newest(tmp_path: Path) -> None:
    """A threshold sweep and a probe-budget sweep are both gap localisation.

    Reducing the study to its newest artifact would silently drop whichever question was asked
    first, and the reader would have no way to know a second run existed.
    """
    write(tmp_path, "gap_localisation_early.json", gap(started_utc="20260802T095621Z"))
    write(tmp_path, "gap_localisation_late.json", gap(started_utc="20260802T095712Z"))

    runs = collect(tmp_path).gap_localisation

    assert [run.provenance.started_utc for run in runs] == [
        "20260802T095712Z",
        "20260802T095621Z",
    ]


def test_a_dirty_commit_is_reported_as_not_reproducible(tmp_path: Path) -> None:
    """Code that is not in the commit the run names cannot be re-run from it."""
    write(tmp_path, "predictive_accuracy_a.json", predictive(commit="abc1234-dirty"))

    assert collect(tmp_path).predictive_accuracy[0].provenance.reproducible is False


def test_a_clean_commit_is_reported_as_reproducible(tmp_path: Path) -> None:
    write(tmp_path, "predictive_accuracy_a.json", predictive())

    assert collect(tmp_path).predictive_accuracy[0].provenance.reproducible is True


def test_a_run_with_no_commit_at_all_is_not_reported_as_reproducible(tmp_path: Path) -> None:
    """An artifact written where git could not answer names no tree to re-run from."""
    write(tmp_path, "predictive_accuracy_a.json", predictive(commit="unknown"))

    assert collect(tmp_path).predictive_accuracy[0].provenance.reproducible is False


def test_one_unreadable_file_does_not_hide_the_studies_that_loaded(tmp_path: Path) -> None:
    """The failure this guards against is a defense demo going blank over a stale artifact."""
    write(tmp_path, "predictive_accuracy_a.json", predictive())
    (tmp_path / "broken.json").write_text("{not json", encoding="utf-8")

    response = collect(tmp_path)

    assert len(response.predictive_accuracy) == 1
    # Unparseable JSON is not a recognisable artifact at all, so it is skipped rather than
    # named: there is no study to attribute it to.
    assert response.unreadable == []


def test_an_artifact_missing_its_metrics_is_named_with_the_reason(tmp_path: Path) -> None:
    body = predictive()
    del body["metrics"]
    write(tmp_path, "predictive_accuracy_a.json", body)

    response = collect(tmp_path)

    assert response.predictive_accuracy == []
    assert response.unreadable[0].artifact == "predictive_accuracy_a.json"
    assert "metrics" in response.unreadable[0].reason


def test_an_unrecognised_study_is_named_rather_than_dropped(tmp_path: Path) -> None:
    write(tmp_path, "future_study.json", {"study": "transfer", "started_utc": "20260901T000000Z"})

    response = collect(tmp_path)

    assert response.unreadable[0].reason == "Unrecognised study 'transfer'."


def test_fitted_parameters_are_flattened_onto_the_component_row(tmp_path: Path) -> None:
    """The screen plots AUC against guess rate; nesting would push that join into the client."""
    write(tmp_path, "predictive_accuracy_a.json", predictive())

    component = collect(tmp_path).predictive_accuracy[0].per_component[0]

    assert component.component == "absolute_value"
    assert component.guesses == 0.4637
    assert component.slips == 0.0301


def test_a_component_row_without_parameters_is_reported_not_defaulted(tmp_path: Path) -> None:
    body = predictive()
    del body["per_component"][0]["parameters"]
    write(tmp_path, "predictive_accuracy_a.json", body)

    response = collect(tmp_path)

    assert response.predictive_accuracy == []
    assert "fitted parameters" in response.unreadable[0].reason


def test_optional_verdict_breakdown_is_absent_when_the_run_did_not_record_it(
    tmp_path: Path,
) -> None:
    """The earlier sweep recorded verdict counts; the later one recorded gap parameters.

    Neither is filled in for the other, because a zero would read as a measurement.
    """
    write(tmp_path, "gap_localisation_a.json", gap())

    point = collect(tmp_path).gap_localisation[0].per_threshold[0].per_budget[0]

    assert point.verdicts is None
    assert point.gap_parameters_by_verdict is None


@pytest.mark.parametrize("missing", ["study", "started_utc"])
def test_a_file_without_study_or_timestamp_is_not_an_artifact(tmp_path: Path, missing: str) -> None:
    body = predictive()
    del body[missing]
    write(tmp_path, "something.json", body)

    response = collect(tmp_path)

    assert response.predictive_accuracy == []
    assert response.unreadable == []
