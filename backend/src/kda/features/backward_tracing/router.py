from typing import Annotated

from fastapi import APIRouter, Depends, status

from kda.api.dependencies import get_tracer
from kda.domain import KnowledgeComponentId
from kda.features.backward_tracing.schemas import TraceRequest, TraceResponse
from kda.features.backward_tracing.tracer import BackwardTracer

router = APIRouter(prefix="/traces", tags=["backward-tracing"])


@router.post(
    "",
    response_model=TraceResponse,
    status_code=status.HTTP_200_OK,
    summary="Trace a failed component back to the earliest unmastered prerequisite",
    responses={404: {"description": "the component is not in the prerequisite graph"}},
)
def create_trace(
    request: TraceRequest,
    tracer: Annotated[BackwardTracer, Depends(get_tracer)],
) -> TraceResponse:
    """POST rather than GET: a trace is a computation over a learner, not a fetched resource.

    Nothing is written, so it is safe to repeat; it is not idempotent in the REST sense only
    because its answer changes as the learner's evidence does.
    """
    result = tracer.trace(
        student_id=request.student_id,
        failed_component=KnowledgeComponentId(request.failed_component_id),
    )
    return TraceResponse.of(result)
