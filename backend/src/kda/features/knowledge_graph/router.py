"""The HTTP boundary for the prerequisite graph.

Built by the composition root and handed its provider, for the reason set out in the backward
tracing router: a slice must not import `kda.api` to find its dependencies.
"""

from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, status

from kda.domain import KnowledgeComponentId
from kda.features.knowledge_graph.errors import ComponentNotInGraphError
from kda.features.knowledge_graph.graph import PrerequisiteGraph
from kda.features.knowledge_graph.schemas import ComponentResponse, GraphResponse


def build_router(graph_provider: Callable[[], PrerequisiteGraph]) -> APIRouter:
    router = APIRouter(prefix="/graph", tags=["knowledge-graph"])

    @router.get(
        "",
        response_model=GraphResponse,
        status_code=status.HTTP_200_OK,
        summary="The prerequisite graph as ingested, with its structural statistics",
    )
    def read_graph(graph: Annotated[PrerequisiteGraph, Depends(graph_provider)]) -> GraphResponse:
        """What was ingested, not what the source CSV currently says.

        The teacher dashboard draws from this, so it serves the same structure the tracer
        walks. Reading them from two places would let the picture and the diagnosis disagree.
        """
        return GraphResponse.of(graph)

    @router.get(
        "/components/{component_id}",
        response_model=ComponentResponse,
        status_code=status.HTTP_200_OK,
        summary="One component's direct prerequisites and full ancestry",
        responses={404: {"description": "the component is not in the prerequisite graph"}},
    )
    def read_component(
        component_id: str,
        graph: Annotated[PrerequisiteGraph, Depends(graph_provider)],
    ) -> ComponentResponse:
        component = KnowledgeComponentId(component_id)
        if component not in graph:
            raise ComponentNotInGraphError(component)
        return ComponentResponse(
            component_id=component,
            direct_prerequisites=list(graph.direct_prerequisites(component)),
            ancestors=list(graph.ancestors(component)),
        )

    return router
