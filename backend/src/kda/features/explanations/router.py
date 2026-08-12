"""The HTTP boundary for asking a model to explain a figure.

Built by the composition root and handed an explainer, for the reason set out in the backward
tracing router: a slice must not import `kda.api` to find its dependencies.
"""

from collections.abc import Callable
from typing import Protocol

from fastapi import APIRouter, status

from kda.features.explanations.explanation import Explanation, ExplanationRequest
from kda.features.explanations.schemas import (
    MAX_FACT_LENGTH,
    ExplanationRequestBody,
    ExplanationResponse,
)


class Explainer(Protocol):
    def explain(self, request: ExplanationRequest) -> Explanation: ...


ExplainerProvider = Callable[[], Explainer]


def build_router(explainer_provider: ExplainerProvider) -> APIRouter:
    router = APIRouter(prefix="/explanations", tags=["explanations"])

    @router.post(
        "",
        response_model=ExplanationResponse,
        status_code=status.HTTP_200_OK,
        summary="Put a figure this system computed into plain words",
        responses={
            422: {"description": "the model returned nothing usable"},
            503: {"description": "no gateway is reachable, or no model is configured"},
        },
    )
    def explain(request: ExplanationRequestBody) -> ExplanationResponse:
        """The model explains; it never computes.

        Every figure arrives already decided by the tracer, by BKT, or by an evaluation
        script, and the prompt says so. Nothing on the screen depends on this call succeeding:
        the deterministic text is rendered first and stays, and a failure here costs a
        paragraph.
        """
        facts = {name: value[:MAX_FACT_LENGTH] for name, value in request.facts.items()}
        explanation = explainer_provider().explain(
            ExplanationRequest(topic=request.topic, facts=facts)
        )
        return ExplanationResponse.of(explanation)

    return router
