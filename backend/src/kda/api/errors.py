"""Domain errors mapped to HTTP status codes at the boundary, and nowhere else.

Slices raise their own exceptions and know nothing about HTTP. This is the single place that
decides what each means to a client, so a new caller cannot invent its own interpretation.
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from kda.features.backward_tracing import (
    TraceDepthExceededError,
    UnknownStartComponentError,
)
from kda.features.curriculum_authoring.errors import UnknownSubDomainError
from kda.features.knowledge_graph import ComponentNotInGraphError, KnowledgeGraphError
from kda.features.mastery import MasteryBackendError
from kda.features.mastery.errors import (
    InsufficientOpportunitiesError,
    UnknownKnowledgeComponentError,
)


def _problem(status: int, title: str, detail: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"title": title, "detail": detail})


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(UnknownStartComponentError)
    async def _unknown_start(request: Request, error: UnknownStartComponentError) -> JSONResponse:
        del request
        return _problem(404, "unknown_component", str(error))

    @app.exception_handler(UnknownKnowledgeComponentError)
    async def _unknown_component(
        request: Request, error: UnknownKnowledgeComponentError
    ) -> JSONResponse:
        del request
        return _problem(404, "unknown_component", str(error))

    @app.exception_handler(InsufficientOpportunitiesError)
    async def _insufficient(
        request: Request, error: InsufficientOpportunitiesError
    ) -> JSONResponse:
        del request
        # 422 rather than 500: the request is well formed, but the data cannot support the
        # estimate it asks for, and that is a fact about the dataset the caller should see.
        return _problem(422, "insufficient_opportunities", str(error))

    # Registered before the KnowledgeGraphError handler below, which would otherwise catch it
    # as a subclass and report a lookup miss as a 500.
    @app.exception_handler(ComponentNotInGraphError)
    async def _not_in_graph(request: Request, error: ComponentNotInGraphError) -> JSONResponse:
        del request
        return _problem(404, "unknown_component", str(error))

    @app.exception_handler(UnknownSubDomainError)
    async def _unknown_sub_domain(request: Request, error: UnknownSubDomainError) -> JSONResponse:
        del request
        return _problem(404, "unknown_sub_domain", str(error))

    @app.exception_handler(TraceDepthExceededError)
    async def _depth(request: Request, error: TraceDepthExceededError) -> JSONResponse:
        del request
        return _problem(500, "trace_depth_exceeded", str(error))

    @app.exception_handler(KnowledgeGraphError)
    async def _graph(request: Request, error: KnowledgeGraphError) -> JSONResponse:
        del request
        return _problem(500, "knowledge_graph_error", str(error))

    @app.exception_handler(MasteryBackendError)
    async def _backend(request: Request, error: MasteryBackendError) -> JSONResponse:
        del request
        # 503: the installation cannot produce trustworthy estimates, so refusing to serve is
        # the correct answer. See ADR-0003.
        return _problem(503, "mastery_backend_unusable", str(error))
