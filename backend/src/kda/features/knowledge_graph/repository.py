from collections.abc import Iterable
from typing import Protocol

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from kda.domain import KnowledgeComponentId
from kda.features.knowledge_graph.graph import PrerequisiteEdge, PrerequisiteGraph
from kda.features.knowledge_graph.junyi import JunyiExercise
from kda.features.knowledge_graph.models import KnowledgeComponentRow, PrerequisiteEdgeRow


class KnowledgeGraphWriter(Protocol):
    """What ingestion needs, which is only the ability to write.

    Kept separate from the full repository so a test double for ingestion does not have to
    implement reads it never performs.
    """

    def replace_all(
        self,
        exercises: Iterable[JunyiExercise],
        edges: Iterable[PrerequisiteEdge],
    ) -> None:
        """Persist these components and edges as the complete prerequisite structure."""


class KnowledgeGraphRepository(KnowledgeGraphWriter, Protocol):
    def load_graph(self) -> PrerequisiteGraph:
        """Rebuild the persisted structure, validated acyclic as any graph is."""

    def component_count(self) -> int: ...

    def edge_count(self) -> int: ...


class SqlAlchemyKnowledgeGraphRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def replace_all(
        self,
        exercises: Iterable[JunyiExercise],
        edges: Iterable[PrerequisiteEdge],
    ) -> None:
        # Ingestion is defined as re-runnable from clean, so the previous structure is
        # removed rather than merged. Edges go first because they reference components.
        self._session.execute(delete(PrerequisiteEdgeRow))
        self._session.execute(delete(KnowledgeComponentRow))
        self._session.flush()

        self._session.add_all(
            KnowledgeComponentRow(
                id=exercise.component_id, topic=exercise.topic, area=exercise.area
            )
            for exercise in exercises
        )
        self._session.flush()

        self._session.add_all(
            PrerequisiteEdgeRow(prerequisite_id=edge.prerequisite, dependent_id=edge.dependent)
            for edge in edges
        )
        self._session.flush()

    def load_graph(self) -> PrerequisiteGraph:
        components = [
            KnowledgeComponentId(row.id)
            for row in self._session.execute(select(KnowledgeComponentRow)).scalars()
        ]
        edges = [
            PrerequisiteEdge(
                prerequisite=KnowledgeComponentId(row.prerequisite_id),
                dependent=KnowledgeComponentId(row.dependent_id),
            )
            for row in self._session.execute(select(PrerequisiteEdgeRow)).scalars()
        ]
        return PrerequisiteGraph(components=components, edges=edges)

    def component_count(self) -> int:
        return int(self._session.query(KnowledgeComponentRow).count())

    def edge_count(self) -> int:
        return int(self._session.query(PrerequisiteEdgeRow).count())
