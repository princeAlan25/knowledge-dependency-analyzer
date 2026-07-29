from collections.abc import Iterable, Sequence
from dataclasses import dataclass

import networkx as nx

from kda.domain import KnowledgeComponentId
from kda.features.knowledge_graph.errors import (
    CyclicPrerequisiteError,
    UnknownPrerequisiteError,
)


@dataclass(frozen=True, slots=True)
class PrerequisiteEdge:
    """`prerequisite` must be mastered before `dependent` is attempted."""

    prerequisite: KnowledgeComponentId
    dependent: KnowledgeComponentId


@dataclass(frozen=True, slots=True)
class GraphStatistics:
    component_count: int
    edge_count: int
    root_count: int
    leaf_count: int
    isolated_count: int
    max_depth: int

    def render(self) -> str:
        return (
            f"components={self.component_count} edges={self.edge_count} "
            f"roots={self.root_count} leaves={self.leaf_count} "
            f"isolated={self.isolated_count} max_depth={self.max_depth}"
        )


class PrerequisiteGraph:
    """A directed acyclic graph of prerequisite relations, validated at construction.

    Edges point from prerequisite to dependent, so a component's ancestors are exactly the
    knowledge it presupposes. Backward tracing walks that ancestry.
    """

    def __init__(
        self,
        components: Iterable[KnowledgeComponentId],
        edges: Iterable[PrerequisiteEdge],
    ) -> None:
        graph: nx.DiGraph[KnowledgeComponentId] = nx.DiGraph()
        # Sorted so that node and edge iteration order is stable across runs; downstream
        # traversal and reported statistics have to be reproducible.
        graph.add_nodes_from(sorted(components))

        for edge in sorted(edges, key=lambda e: (e.prerequisite, e.dependent)):
            for endpoint in (edge.prerequisite, edge.dependent):
                if endpoint not in graph:
                    known = edge.dependent if endpoint == edge.prerequisite else edge.prerequisite
                    raise UnknownPrerequisiteError(dependent=known, missing=endpoint)
            graph.add_edge(edge.prerequisite, edge.dependent)

        cycle = _first_cycle(graph)
        if cycle is not None:
            raise CyclicPrerequisiteError(cycle)

        self._graph = graph

    def __contains__(self, component: KnowledgeComponentId) -> bool:
        return component in self._graph

    def __len__(self) -> int:
        return int(self._graph.number_of_nodes())

    @property
    def components(self) -> tuple[KnowledgeComponentId, ...]:
        return tuple(sorted(self._graph.nodes))

    @property
    def edges(self) -> tuple[PrerequisiteEdge, ...]:
        return tuple(
            PrerequisiteEdge(prerequisite=source, dependent=target)
            for source, target in sorted(self._graph.edges)
        )

    def direct_prerequisites(
        self, component: KnowledgeComponentId
    ) -> tuple[KnowledgeComponentId, ...]:
        return tuple(sorted(self._graph.predecessors(component)))

    def ancestors(self, component: KnowledgeComponentId) -> tuple[KnowledgeComponentId, ...]:
        """Every component that `component` transitively presupposes."""
        return tuple(sorted(nx.ancestors(self._graph, component)))

    def roots(self) -> tuple[KnowledgeComponentId, ...]:
        return tuple(sorted(node for node in self._graph.nodes if self._graph.in_degree(node) == 0))

    def statistics(self) -> GraphStatistics:
        isolated = [
            node
            for node in self._graph.nodes
            if self._graph.in_degree(node) == 0 and self._graph.out_degree(node) == 0
        ]
        leaves = [node for node in self._graph.nodes if self._graph.out_degree(node) == 0]
        return GraphStatistics(
            component_count=self._graph.number_of_nodes(),
            edge_count=self._graph.number_of_edges(),
            root_count=len(self.roots()),
            leaf_count=len(leaves),
            isolated_count=len(isolated),
            max_depth=_longest_path_length(self._graph),
        )


def _first_cycle(
    graph: "nx.DiGraph[KnowledgeComponentId]",
) -> Sequence[KnowledgeComponentId] | None:
    try:
        cycle = nx.find_cycle(graph, orientation="original")
    except nx.NetworkXNoCycle:
        return None
    nodes = [source for source, _target, _direction in cycle]
    return [*nodes, nodes[0]]


def _longest_path_length(graph: "nx.DiGraph[KnowledgeComponentId]") -> int:
    """Edge count of the longest prerequisite chain, which bounds backward traversal depth."""
    if graph.number_of_edges() == 0:
        return 0
    return int(nx.dag_longest_path_length(graph))
