"""The HTTP boundary for enrolling learners and recording what they answered.

Built by the composition root and handed its dependencies, for the reason set out in the
backward tracing router: a slice must not import `kda.api` to find them.
"""

from collections.abc import Callable, Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, status

from kda.domain import KnowledgeComponentId
from kda.features.learners.diagnosis import DiagnosisRunner, EvidenceReader
from kda.features.learners.learner import ConceptOutcomes
from kda.features.learners.marks import Mark, MarkBounds, MarkBoundsReader
from kda.features.learners.repository import LearnerRepository
from kda.features.learners.schemas import (
    ConceptVerdictResponse,
    DiagnoseRequest,
    DiagnosisResponse,
    EvidenceSummaryResponse,
    LearnerEvidenceResponse,
    LearnerListResponse,
    LearnerMarksResponse,
    LearnerResponse,
    MarkBoundsResponse,
    RecordAttemptsRequest,
    RecordAttemptsResponse,
    RecordedAttemptResponse,
    RecordedMarkResponse,
    RecordMarksRequest,
    RecordMarksResponse,
    RegisterLearnerRequest,
)
from kda.features.learners.service import (
    record_marks,
    record_outcomes,
    register,
    require_learner,
)

RepositoryProvider = Callable[[], Iterator[LearnerRepository]]

# Resolved through `Depends` rather than called directly in the handlers. Both read live state -
# the identifiers already in use, and the concepts in the graph - so calling them inline would
# make them unoverridable, and every test of this router would need a database. That is exactly
# what happened: the API tests passed only while Postgres was up, and failed the moment it was
# not, having been testing the real graph all along.
CodeSetProvider = Callable[[], frozenset[str]]


def _bounds_response(bounds: MarkBounds) -> MarkBoundsResponse:
    return MarkBoundsResponse(
        component_id=bounds.component,
        score=bounds.score,
        out_of=bounds.out_of,
        lowest=bounds.lowest,
        highest=bounds.highest,
        assumed=bounds.assumed,
        spread=bounds.spread,
        too_ambiguous=bounds.too_ambiguous,
    )


def build_router(
    repository_provider: RepositoryProvider,
    reserved_codes: CodeSetProvider,
    known_components: CodeSetProvider,
    run_diagnosis: DiagnosisRunner,
    read_evidence: EvidenceReader,
    read_mark_bounds: MarkBoundsReader,
) -> APIRouter:
    router = APIRouter(prefix="/learners", tags=["learners"])

    @router.post(
        "",
        response_model=LearnerResponse,
        status_code=status.HTTP_201_CREATED,
        summary="Register a learner under a code nothing else answers to",
        responses={409: {"description": "the code is already in use"}},
    )
    def register_learner(
        request: RegisterLearnerRequest,
        repository: Annotated[LearnerRepository, Depends(repository_provider)],
        reserved: Annotated[frozenset[str], Depends(reserved_codes)],
    ) -> LearnerResponse:
        learner = register(
            repository,
            code=request.code,
            year_group=request.year_group,
            class_label=request.class_label,
            note=request.note,
            reserved=reserved,
        )
        return LearnerResponse.of(learner)

    @router.get(
        "",
        response_model=LearnerListResponse,
        status_code=status.HTTP_200_OK,
        summary="Every registered learner",
    )
    def list_learners(
        repository: Annotated[LearnerRepository, Depends(repository_provider)],
    ) -> LearnerListResponse:
        return LearnerListResponse(
            learners=[LearnerResponse.of(learner) for learner in repository.all_learners()]
        )

    @router.get(
        "/{code}",
        response_model=LearnerResponse,
        status_code=status.HTTP_200_OK,
        summary="One registered learner",
        responses={404: {"description": "no learner is registered under this code"}},
    )
    def read_learner(
        code: str,
        repository: Annotated[LearnerRepository, Depends(repository_provider)],
    ) -> LearnerResponse:
        return LearnerResponse.of(require_learner(repository, code))

    @router.post(
        "/{code}/attempts",
        response_model=RecordAttemptsResponse,
        status_code=status.HTTP_201_CREATED,
        summary="Record what a learner answered, one sitting at a time",
        responses={
            404: {"description": "unknown learner, or a concept not in the graph"},
            422: {"description": "a concept was given with no outcomes"},
        },
    )
    def record_attempts(
        code: str,
        request: RecordAttemptsRequest,
        repository: Annotated[LearnerRepository, Depends(repository_provider)],
        known: Annotated[frozenset[str], Depends(known_components)],
    ) -> RecordAttemptsResponse:
        """POST rather than PUT: each sitting adds to the record, it does not replace it.

        A correction is a further attempt, not an edit. A record that could be revised after a
        posterior had been computed from it would make that posterior unreproducible, and the
        journey would show a history that no longer explains the numbers beside it.
        """
        session_id, written = record_outcomes(
            repository,
            code=code,
            outcomes=[
                ConceptOutcomes(
                    component=KnowledgeComponentId(entry.component_id),
                    outcomes=entry.outcomes,
                )
                for entry in request.concepts
            ],
            known_components=known,
        )
        return RecordAttemptsResponse(
            code=code,
            session_id=session_id,
            recorded=len(written),
            correct=sum(1 for attempt in written if attempt.correct),
            attempts=[RecordedAttemptResponse.of(attempt) for attempt in written],
        )

    @router.post(
        "/{code}/marks",
        response_model=RecordMarksResponse,
        status_code=status.HTTP_201_CREATED,
        summary="Record a score out of a total, and what it implies about mastery",
        responses={
            404: {"description": "unknown learner, or a concept not in the graph"},
            422: {"description": "a score that is impossible out of its total"},
        },
    )
    def record_marks_for(
        code: str,
        request: RecordMarksRequest,
        repository: Annotated[LearnerRepository, Depends(repository_provider)],
        known: Annotated[frozenset[str], Depends(known_components)],
    ) -> RecordMarksResponse:
        """Marks are how a teacher already writes scores down, so marks go in.

        What comes back is not only a confirmation. A mark records how many answers were right
        and never the order, and the estimate depends on the order more than most people
        expect, so the response carries the range the mark could imply. On a dry run nothing
        is written and only that range comes back, which is what lets a screen warn before a
        teacher commits to a reading the mark does not support.
        """
        learner = require_learner(repository, code)
        marks = [
            Mark(
                component=KnowledgeComponentId(entry.component_id),
                score=entry.score,
                out_of=entry.out_of,
            )
            for entry in request.marks
        ]
        bounds = read_mark_bounds(learner.code, marks)

        if request.dry_run:
            return RecordMarksResponse(
                code=learner.code,
                session_id="",
                marks_recorded=0,
                attempts_derived=0,
                banked=False,
                bounds=[_bounds_response(entry) for entry in bounds],
            )

        session_id, written = record_marks(
            repository,
            code=learner.code,
            marks=marks,
            known_components=known,
        )
        return RecordMarksResponse(
            code=learner.code,
            session_id=session_id,
            marks_recorded=len(marks),
            attempts_derived=len(written),
            banked=True,
            bounds=[_bounds_response(entry) for entry in bounds],
        )

    @router.get(
        "/{code}/marks",
        response_model=LearnerMarksResponse,
        status_code=status.HTTP_200_OK,
        summary="Every mark recorded for this learner, as it was written",
        responses={404: {"description": "no learner is registered under this code"}},
    )
    def read_marks(
        code: str,
        repository: Annotated[LearnerRepository, Depends(repository_provider)],
    ) -> LearnerMarksResponse:
        learner = require_learner(repository, code)
        return LearnerMarksResponse(
            code=learner.code,
            marks=[RecordedMarkResponse.of(mark) for mark in repository.marks_for(learner.code)],
        )

    @router.get(
        "/{code}/evidence",
        response_model=LearnerEvidenceResponse,
        status_code=status.HTTP_200_OK,
        summary="What has been recorded for this learner, and how much is still usable",
        responses={404: {"description": "no learner is registered under this code"}},
    )
    def read_evidence_for(
        code: str,
        repository: Annotated[LearnerRepository, Depends(repository_provider)],
    ) -> LearnerEvidenceResponse:
        learner = require_learner(repository, code)
        summaries = read_evidence(learner.code)
        return LearnerEvidenceResponse(
            code=learner.code,
            total_recorded=sum(entry.recorded for entry in summaries),
            total_unseen=sum(entry.unseen for entry in summaries),
            concepts=[
                EvidenceSummaryResponse(
                    component_id=entry.component,
                    recorded=entry.recorded,
                    correct=entry.correct,
                    consumed=entry.consumed,
                    unseen=entry.unseen,
                )
                for entry in summaries
            ],
        )

    @router.post(
        "/{code}/diagnose",
        response_model=DiagnosisResponse,
        status_code=status.HTTP_200_OK,
        summary="Diagnose a learner from the evidence recorded about them, and bank it",
        responses={
            404: {"description": "unknown learner, or the failed concept is not in the graph"},
            422: {"description": "nothing has been recorded for this learner"},
        },
    )
    def diagnose(
        code: str,
        request: DiagnoseRequest,
        repository: Annotated[LearnerRepository, Depends(repository_provider)],
    ) -> DiagnosisResponse:
        """The whole pipeline, end to end, on one learner's real recorded answers.

        Unlike `POST /traces`, which estimates from stored priors alone, this serves the
        learner's recorded attempts as probes and updates the estimate answer by answer. It is
        therefore the only endpoint that both computes a diagnosis and writes what it learned.
        """
        learner = require_learner(repository, code)
        outcome = run_diagnosis(
            code=learner.code,
            failed_component=request.failed_component_id,
            budget=request.budget,
            probes_per_component=request.probes_per_component,
            dry_run=request.dry_run,
        )
        return DiagnosisResponse(
            code=outcome.code,
            failed_component_id=outcome.failed_component,
            halt_reason=outcome.halt_reason,
            gap_component_id=outcome.gap_component,
            threshold=outcome.threshold,
            visited=outcome.visited,
            probes_served=outcome.probes_served,
            budget_exhausted=outcome.budget_exhausted,
            weak_verdicts=outcome.weak_verdicts,
            gap_is_weak=outcome.gap_is_weak,
            gap_rested_on_evidence=outcome.gap_rested_on_evidence,
            unevidenced=list(outcome.unevidenced),
            session_id=outcome.session_id,
            banked=outcome.banked,
            steps=[
                ConceptVerdictResponse(
                    component_id=step.component,
                    prior=step.prior,
                    posterior=step.posterior,
                    mastered=step.mastered,
                    probes_served=step.probes_served,
                    evidence=step.evidence,
                    discriminability=step.discriminability,
                    weak=step.weak,
                    ran_out_of_evidence=step.ran_out_of_evidence,
                )
                for step in outcome.steps
            ],
        )

    return router
