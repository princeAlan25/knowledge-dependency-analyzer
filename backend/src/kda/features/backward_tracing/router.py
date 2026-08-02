"""The HTTP boundary for backward tracing.

The router is built by the composition root and handed the provider it needs, rather than
importing one. A slice that reaches into `kda.api` to find its dependencies inverts the
layering ADR-0001 sets out: the composition root is supposed to know about the slices, not the
other way round. Taking the provider as an argument keeps the arrow pointing one way, and the
slice remains removable without touching anything but the line that mounts it.
"""

from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, status

from kda.domain import KnowledgeComponentId
from kda.features.backward_tracing.schemas import TraceRequest, TraceResponse
from kda.features.backward_tracing.tracer import BackwardTracer

TracerFactory = Callable[[str], BackwardTracer]


def build_router(factory_provider: Callable[[], TracerFactory]) -> APIRouter:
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
        build_tracer: Annotated[TracerFactory, Depends(factory_provider)],
    ) -> TraceResponse:
        """POST rather than GET: a trace is a computation over a learner, not a fetched resource.

        Nothing is written, so it is safe to repeat; it is not idempotent in the REST sense
        only because its answer changes as the learner's evidence does.

        A tracer is built per learner rather than shared, because the priors it starts from
        are theirs. See `tracer_for` in the composition root.
        """
        result = build_tracer(request.student_id).trace(
            student_id=request.student_id,
            failed_component=KnowledgeComponentId(request.failed_component_id),
        )
        return TraceResponse.of(result)

    return router
