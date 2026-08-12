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
from kda.features.explanations import EmptyExplanationError, ExplainerUnavailableError
from kda.features.knowledge_graph import ComponentNotInGraphError, KnowledgeGraphError
from kda.features.learners import (
    EmptyAttemptSequenceError,
    InvalidLearnerCodeError,
    InvalidMarkError,
    LearnerCodeInUseError,
    NoRecordedEvidenceError,
    UnknownComponentError,
    UnknownLearnerError,
)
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

    @app.exception_handler(UnknownLearnerError)
    async def _unknown_learner(request: Request, error: UnknownLearnerError) -> JSONResponse:
        del request
        return _problem(404, "unknown_learner", str(error))

    @app.exception_handler(UnknownComponentError)
    async def _unknown_recorded_component(
        request: Request, error: UnknownComponentError
    ) -> JSONResponse:
        del request
        return _problem(404, "unknown_component", str(error))

    @app.exception_handler(LearnerCodeInUseError)
    async def _code_in_use(request: Request, error: LearnerCodeInUseError) -> JSONResponse:
        del request
        # 409 rather than 422: the request is valid and the conflict is with the current state
        # of the system, which is exactly what a client should retry with a different code.
        return _problem(409, "learner_code_in_use", str(error))

    @app.exception_handler(InvalidLearnerCodeError)
    async def _bad_code(request: Request, error: InvalidLearnerCodeError) -> JSONResponse:
        del request
        return _problem(422, "invalid_learner_code", str(error))

    @app.exception_handler(InvalidMarkError)
    async def _bad_mark(request: Request, error: InvalidMarkError) -> JSONResponse:
        del request
        return _problem(422, "invalid_mark", str(error))

    @app.exception_handler(EmptyAttemptSequenceError)
    async def _empty_attempts(request: Request, error: EmptyAttemptSequenceError) -> JSONResponse:
        del request
        return _problem(422, "empty_attempt_sequence", str(error))

    @app.exception_handler(NoRecordedEvidenceError)
    async def _no_evidence(request: Request, error: NoRecordedEvidenceError) -> JSONResponse:
        del request
        # 422 for the same reason as insufficient opportunities: the request is well formed and
        # the data cannot answer it, which the caller is entitled to be told plainly.
        return _problem(422, "no_recorded_evidence", str(error))

    @app.exception_handler(TraceDepthExceededError)
    async def _depth(request: Request, error: TraceDepthExceededError) -> JSONResponse:
        del request
        return _problem(500, "trace_depth_exceeded", str(error))

    @app.exception_handler(KnowledgeGraphError)
    async def _graph(request: Request, error: KnowledgeGraphError) -> JSONResponse:
        del request
        return _problem(500, "knowledge_graph_error", str(error))

    @app.exception_handler(ExplainerUnavailableError)
    async def _no_explainer(request: Request, error: ExplainerUnavailableError) -> JSONResponse:
        del request
        # 503 rather than 500: nobody having started the gateway is the ordinary state, not a
        # fault, and the screen is built to lose a paragraph rather than break.
        return _problem(503, "explainer_unavailable", str(error))

    @app.exception_handler(EmptyExplanationError)
    async def _empty_explanation(request: Request, error: EmptyExplanationError) -> JSONResponse:
        del request
        return _problem(422, "empty_explanation", str(error))

    @app.exception_handler(MasteryBackendError)
    async def _backend(request: Request, error: MasteryBackendError) -> JSONResponse:
        del request
        # 503: the installation cannot produce trustworthy estimates, so refusing to serve is
        # the correct answer. See ADR-0003.
        return _problem(503, "mastery_backend_unusable", str(error))
