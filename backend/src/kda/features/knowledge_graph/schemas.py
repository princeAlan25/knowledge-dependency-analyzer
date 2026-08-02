from pydantic import BaseModel, Field

from kda.features.knowledge_graph.graph import GraphStatistics, PrerequisiteGraph


class GraphStatisticsResponse(BaseModel):
    components: int
    edges: int
    roots: int
    leaves: int
    isolated: int
    max_depth: int = Field(description="Edge count of the longest prerequisite chain")

    @classmethod
    def of(cls, statistics: GraphStatistics) -> "GraphStatisticsResponse":
        return cls(
            components=statistics.component_count,
            edges=statistics.edge_count,
            roots=statistics.root_count,
            leaves=statistics.leaf_count,
            isolated=statistics.isolated_count,
            max_depth=statistics.max_depth,
        )


class PrerequisiteEdgeResponse(BaseModel):
    prerequisite_id: str
    dependent_id: str


class GraphResponse(BaseModel):
    """The whole DAG in one response.

    Sent whole rather than paged because it is small — hundreds of components, under a
    thousand edges — and because the teacher dashboard renders it as a single layout. Paging a
    graph would push the reassembly onto the client for no benefit at this size.
    """

    statistics: GraphStatisticsResponse
    component_ids: list[str]
    edges: list[PrerequisiteEdgeResponse]

    @classmethod
    def of(cls, graph: PrerequisiteGraph) -> "GraphResponse":
        return cls(
            statistics=GraphStatisticsResponse.of(graph.statistics()),
            component_ids=list(graph.components),
            edges=[
                PrerequisiteEdgeResponse(
                    prerequisite_id=edge.prerequisite, dependent_id=edge.dependent
                )
                for edge in graph.edges
            ],
        )


class ComponentResponse(BaseModel):
    component_id: str
    direct_prerequisites: list[str]
    ancestors: list[str] = Field(
        description="Everything this component transitively presupposes, which is what a "
        "backward trace may visit"
    )
