"""The HTTP boundary for reading evaluation results.

Read-only by design. Running a study is a long, seeded, artifact-writing job that belongs to a
script under `evaluation/`, not to a web request: a run triggered from a browser would have no
recorded configuration, and a number nobody can re-run is a number that cannot go in a thesis.

The directory is supplied by the composition root rather than read from settings here, so the
slice has no opinion about where results live and tests need no environment.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, status

from kda.features.evaluation_results.schemas import EvaluationResponse
from kda.features.evaluation_results.service import collect

ResultsDirProvider = Callable[[], Path]


def build_router(results_dir_provider: ResultsDirProvider) -> APIRouter:
    router = APIRouter(prefix="/evaluation", tags=["evaluation"])

    @router.get(
        "/studies",
        response_model=EvaluationResponse,
        status_code=status.HTTP_200_OK,
        summary="Every evaluation run on disk, with the provenance of each",
    )
    def read_studies(
        results_dir: Annotated[Path, Depends(results_dir_provider)],
    ) -> EvaluationResponse:
        return collect(results_dir)

    return router
