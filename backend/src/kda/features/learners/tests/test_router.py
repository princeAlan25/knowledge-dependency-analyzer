"""The router's own behaviour, with no composition root in sight.

Domain errors are asserted as exceptions rather than as status codes. The mapping from one to
the other belongs to `api/errors.py` and is tested there, in the layer that owns it - importing
it here would have this slice depend on the composition root, which is the thing the
architecture contracts forbid. `lint-imports` caught exactly that and it was right to.
"""

from collections.abc import Iterator, Sequence
from dataclasses import replace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from kda.features.learners.diagnosis import ConceptEvidence, ConceptVerdict, DiagnosisOutcome
from kda.features.learners.errors import (
    InvalidLearnerCodeError,
    InvalidMarkError,
    LearnerCodeInUseError,
    UnknownComponentError,
    UnknownLearnerError,
)
from kda.features.learners.marks import Mark, MarkBounds
from kda.features.learners.repository import LearnerRepository
from kda.features.learners.router import build_router
from kda.features.learners.tests.test_service import FakeRepository

DIAGNOSIS = DiagnosisOutcome(
    code="RP-S1-001",
    failed_component="solving_quadratics",
    halt_reason="gap_found",
    gap_component="adding_fractions",
    threshold=0.95,
    visited=3,
    probes_served=7,
    budget_exhausted=False,
    weak_verdicts=1,
    gap_is_weak=False,
    session_id="abc123",
    banked=True,
    steps=(
        ConceptVerdict(
            component="adding_fractions",
            prior=0.3,
            posterior=0.41,
            mastered=False,
            probes_served=5,
            evidence="fitted",
            discriminability=0.52,
            weak=True,
            ran_out_of_evidence=True,
        ),
    ),
)


KNOWN = frozenset({"adding_fractions", "simplifying_radicals", "solving_quadratics"})


def client_for(
    repository: LearnerRepository,
    reserved: frozenset[str] = frozenset(),
    known: frozenset[str] = KNOWN,
    outcome: DiagnosisOutcome = DIAGNOSIS,
) -> TestClient:
    app = FastAPI()

    def provider() -> Iterator[LearnerRepository]:
        yield repository

    def evidence(code: str) -> Sequence[ConceptEvidence]:
        del code
        return [ConceptEvidence(component="adding_fractions", recorded=5, correct=2, consumed=3)]

    def diagnose(
        *,
        code: str,
        failed_component: str,
        budget: int,
        probes_per_component: int,
        dry_run: bool,
    ) -> DiagnosisOutcome:
        del code, failed_component, budget, probes_per_component
        return outcome if not dry_run else replace(outcome, banked=False)

    def bounds(code: str, marks: Sequence[Mark]) -> Sequence[MarkBounds]:
        del code
        # A wide range on a middling mark and a tight one on a high mark, which is the shape
        # the real calculation produces and the distinction the screen acts on.
        return [
            MarkBounds(
                component=str(mark.component),
                score=mark.score,
                out_of=mark.out_of,
                lowest=0.18 if mark.fraction < 0.7 else 0.93,
                highest=0.98,
                assumed=0.56 if mark.fraction < 0.7 else 0.95,
            )
            for mark in marks
        ]

    app.include_router(
        build_router(provider, lambda: reserved, lambda: known, diagnose, evidence, bounds),
        prefix="/api/v1",
    )
    return TestClient(app)


def register_body(code: str = "RP-S1-001") -> dict[str, str]:
    return {"code": code, "year_group": "S1", "class_label": "1A", "note": ""}


class TestRegistration:
    def test_registering_returns_201_and_the_record(self) -> None:
        response = client_for(FakeRepository()).post("/api/v1/learners", json=register_body())

        assert response.status_code == 201
        body = response.json()
        assert body["code"] == "RP-S1-001"
        assert body["year_group"] == "S1"
        assert "name" not in body

    def test_a_duplicate_code_is_refused(self) -> None:
        client = client_for(FakeRepository())
        client.post("/api/v1/learners", json=register_body())

        with pytest.raises(LearnerCodeInUseError, match="already registered"):
            client.post("/api/v1/learners", json=register_body())

    def test_a_code_the_dataset_holds_is_refused_with_the_reason(self) -> None:
        client = client_for(FakeRepository(), reserved=frozenset({"131169"}))

        with pytest.raises(LearnerCodeInUseError, match="from the dataset"):
            client.post("/api/v1/learners", json=register_body("131169"))

    def test_a_code_with_a_space_is_refused(self) -> None:
        with pytest.raises(InvalidLearnerCodeError, match="cannot contain spaces"):
            client_for(FakeRepository()).post("/api/v1/learners", json=register_body("RP S1 001"))

    def test_an_unknown_year_group_is_rejected_by_the_schema(self) -> None:
        response = client_for(FakeRepository()).post(
            "/api/v1/learners", json={"code": "RP-S4-001", "year_group": "S4"}
        )

        assert response.status_code == 422


class TestRecordingAttempts:
    def test_recording_returns_what_was_written(self) -> None:
        repository = FakeRepository()
        client = client_for(repository)
        client.post("/api/v1/learners", json=register_body())

        response = client.post(
            "/api/v1/learners/RP-S1-001/attempts",
            json={"concepts": [{"component_id": "adding_fractions", "outcomes": [True, False]}]},
        )

        assert response.status_code == 201
        body = response.json()
        assert body["recorded"] == 2
        assert body["correct"] == 1
        assert [a["ordinal"] for a in body["attempts"]] == [0, 1]

    def test_recording_against_an_unregistered_learner_is_refused(self) -> None:
        with pytest.raises(UnknownLearnerError, match="RP-S1-404"):
            client_for(FakeRepository()).post(
                "/api/v1/learners/RP-S1-404/attempts",
                json={"concepts": [{"component_id": "adding_fractions", "outcomes": [True]}]},
            )

    def test_a_concept_with_no_outcomes_is_rejected_by_the_schema(self) -> None:
        repository = FakeRepository()
        client = client_for(repository)
        client.post("/api/v1/learners", json=register_body())

        response = client.post(
            "/api/v1/learners/RP-S1-001/attempts",
            json={"concepts": [{"component_id": "adding_fractions", "outcomes": []}]},
        )

        assert response.status_code == 422

    def test_a_concept_not_in_the_graph_is_named_in_the_error(self) -> None:
        """The foreign key alone would give an IntegrityError and a database traceback.

        A teacher mistyping a concept name is the ordinary case, not an exceptional one.
        """
        repository = FakeRepository()
        client = client_for(repository)
        client.post("/api/v1/learners", json=register_body())

        with pytest.raises(UnknownComponentError, match="multiplying_and_dividing_radicals"):
            client.post(
                "/api/v1/learners/RP-S1-001/attempts",
                json={
                    "concepts": [
                        {"component_id": "multiplying_and_dividing_radicals", "outcomes": [True]}
                    ]
                },
            )

    def test_one_bad_concept_rejects_the_whole_sitting(self) -> None:
        """Partial acceptance would silently double the evidence for the concepts that landed.

        A teacher who mistyped the second of two would have the first recorded, see an error,
        retype both, and end up with the first counted twice.
        """
        repository = FakeRepository()
        client = client_for(repository)
        client.post("/api/v1/learners", json=register_body())

        with pytest.raises(UnknownComponentError):
            client.post(
                "/api/v1/learners/RP-S1-001/attempts",
                json={
                    "concepts": [
                        {"component_id": "adding_fractions", "outcomes": [True]},
                        {"component_id": "not_a_real_concept", "outcomes": [False]},
                    ]
                },
            )

        assert repository.attempts == []

    def test_a_submission_with_no_concepts_is_rejected(self) -> None:
        repository = FakeRepository()
        client = client_for(repository)
        client.post("/api/v1/learners", json=register_body())

        response = client.post("/api/v1/learners/RP-S1-001/attempts", json={"concepts": []})

        assert response.status_code == 422


class TestMarks:
    def test_recording_a_mark_derives_the_answers_it_implies(self) -> None:
        repository = FakeRepository()
        client = client_for(repository)
        client.post("/api/v1/learners", json=register_body())

        response = client.post(
            "/api/v1/learners/RP-S1-001/marks",
            json={"marks": [{"component_id": "adding_fractions", "score": 7, "out_of": 10}]},
        )

        assert response.status_code == 201
        body = response.json()
        assert body["marks_recorded"] == 1
        assert body["attempts_derived"] == 10
        assert body["banked"] is True

    def test_the_mark_is_kept_as_written_beside_the_derived_answers(self) -> None:
        """7 of 10 and 14 of 20 expand differently and would read the same if recovered."""
        repository = FakeRepository()
        client = client_for(repository)
        client.post("/api/v1/learners", json=register_body())
        client.post(
            "/api/v1/learners/RP-S1-001/marks",
            json={"marks": [{"component_id": "adding_fractions", "score": 7, "out_of": 10}]},
        )

        body = client.get("/api/v1/learners/RP-S1-001/marks").json()

        assert body["marks"][0]["score"] == 7
        assert body["marks"][0]["out_of"] == 10
        assert body["marks"][0]["percentage"] == 70

    def test_a_middling_mark_comes_back_flagged_as_too_ambiguous(self) -> None:
        repository = FakeRepository()
        client = client_for(repository)
        client.post("/api/v1/learners", json=register_body())

        body = client.post(
            "/api/v1/learners/RP-S1-001/marks",
            json={"marks": [{"component_id": "adding_fractions", "score": 5, "out_of": 10}]},
        ).json()

        assert body["bounds"][0]["too_ambiguous"] is True
        assert body["bounds"][0]["lowest"] < body["bounds"][0]["highest"]

    def test_a_high_mark_is_not_flagged(self) -> None:
        repository = FakeRepository()
        client = client_for(repository)
        client.post("/api/v1/learners", json=register_body())

        body = client.post(
            "/api/v1/learners/RP-S1-001/marks",
            json={"marks": [{"component_id": "adding_fractions", "score": 9, "out_of": 10}]},
        ).json()

        assert body["bounds"][0]["too_ambiguous"] is False

    def test_a_dry_run_reports_the_range_and_writes_nothing(self) -> None:
        """What lets a screen warn before a teacher commits to a reading."""
        repository = FakeRepository()
        client = client_for(repository)
        client.post("/api/v1/learners", json=register_body())

        body = client.post(
            "/api/v1/learners/RP-S1-001/marks",
            json={
                "marks": [{"component_id": "adding_fractions", "score": 5, "out_of": 10}],
                "dry_run": True,
            },
        ).json()

        assert body["banked"] is False
        assert body["attempts_derived"] == 0
        assert body["bounds"][0]["too_ambiguous"] is True
        assert repository.attempts == []
        assert repository.marks == []

    def test_an_impossible_score_is_refused(self) -> None:
        repository = FakeRepository()
        client = client_for(repository)
        client.post("/api/v1/learners", json=register_body())

        with pytest.raises(InvalidMarkError, match="impossible"):
            client.post(
                "/api/v1/learners/RP-S1-001/marks",
                json={"marks": [{"component_id": "adding_fractions", "score": 11, "out_of": 10}]},
            )

    def test_marks_continue_the_ordinal_sequence_of_earlier_answers(self) -> None:
        """A mark and hand-entered answers land in one sequence, not two."""
        repository = FakeRepository()
        client = client_for(repository)
        client.post("/api/v1/learners", json=register_body())
        client.post(
            "/api/v1/learners/RP-S1-001/attempts",
            json={"concepts": [{"component_id": "adding_fractions", "outcomes": [True, False]}]},
        )

        client.post(
            "/api/v1/learners/RP-S1-001/marks",
            json={"marks": [{"component_id": "adding_fractions", "score": 2, "out_of": 3}]},
        )

        assert [attempt.ordinal for attempt in repository.attempts] == [0, 1, 2, 3, 4]


class TestEvidence:
    def test_reports_what_is_left_as_well_as_what_was_recorded(self) -> None:
        """A learner with plenty of history can still have nothing left to answer with."""
        repository = FakeRepository()
        client = client_for(repository)
        client.post("/api/v1/learners", json=register_body())

        body = client.get("/api/v1/learners/RP-S1-001/evidence").json()

        assert body["total_recorded"] == 5
        assert body["total_unseen"] == 2
        assert body["concepts"][0]["consumed"] == 3


class TestDiagnosis:
    def test_returns_the_walk_and_says_it_was_banked(self) -> None:
        repository = FakeRepository()
        client = client_for(repository)
        client.post("/api/v1/learners", json=register_body())

        response = client.post(
            "/api/v1/learners/RP-S1-001/diagnose",
            json={"failed_component_id": "solving_quadratics"},
        )

        assert response.status_code == 200
        body = response.json()
        assert body["gap_component_id"] == "adding_fractions"
        assert body["halt_reason"] == "gap_found"
        assert body["banked"] is True

    def test_a_dry_run_says_it_changed_nothing(self) -> None:
        repository = FakeRepository()
        client = client_for(repository)
        client.post("/api/v1/learners", json=register_body())

        body = client.post(
            "/api/v1/learners/RP-S1-001/diagnose",
            json={"failed_component_id": "solving_quadratics", "dry_run": True},
        ).json()

        assert body["banked"] is False

    def test_running_out_of_evidence_is_reported_apart_from_a_low_posterior(self) -> None:
        """One means they do not know it; the other means nobody recorded enough to say."""
        repository = FakeRepository()
        client = client_for(repository)
        client.post("/api/v1/learners", json=register_body())

        step = client.post(
            "/api/v1/learners/RP-S1-001/diagnose",
            json={"failed_component_id": "solving_quadratics"},
        ).json()["steps"][0]

        assert step["mastered"] is False
        assert step["ran_out_of_evidence"] is True
        assert step["weak"] is True

    def test_says_when_the_named_gap_rests_on_no_evidence_at_all(self) -> None:
        """The difference between a finding and a starting guess.

        With nothing recorded at the gap, its posterior is the population prior - what an
        average learner would score, presented in a report about a named child. The walk is
        not wrong to stop there, and a teacher is entitled to know which of the two they are
        reading.
        """
        never_probed = replace(
            DIAGNOSIS,
            steps=(replace(DIAGNOSIS.steps[0], probes_served=0, ran_out_of_evidence=True),),
        )
        repository = FakeRepository()
        client = client_for(repository, outcome=never_probed)
        client.post("/api/v1/learners", json=register_body())

        body = client.post(
            "/api/v1/learners/RP-S1-001/diagnose",
            json={"failed_component_id": "solving_quadratics"},
        ).json()

        assert body["gap_rested_on_evidence"] is False
        assert body["unevidenced"] == ["adding_fractions"]

    def test_a_gap_that_was_actually_probed_is_reported_as_evidenced(self) -> None:
        probed = replace(
            DIAGNOSIS,
            steps=(replace(DIAGNOSIS.steps[0], probes_served=4, ran_out_of_evidence=False),),
        )
        repository = FakeRepository()
        client = client_for(repository, outcome=probed)
        client.post("/api/v1/learners", json=register_body())

        body = client.post(
            "/api/v1/learners/RP-S1-001/diagnose",
            json={"failed_component_id": "solving_quadratics"},
        ).json()

        assert body["gap_rested_on_evidence"] is True
        assert body["unevidenced"] == []

    def test_diagnosing_an_unregistered_learner_is_refused(self) -> None:
        with pytest.raises(UnknownLearnerError):
            client_for(FakeRepository()).post(
                "/api/v1/learners/RP-S1-404/diagnose",
                json={"failed_component_id": "solving_quadratics"},
            )

    def test_a_budget_outside_its_bounds_is_rejected(self) -> None:
        repository = FakeRepository()
        client = client_for(repository)
        client.post("/api/v1/learners", json=register_body())

        response = client.post(
            "/api/v1/learners/RP-S1-001/diagnose",
            json={"failed_component_id": "solving_quadratics", "budget": 0},
        )

        assert response.status_code == 422
