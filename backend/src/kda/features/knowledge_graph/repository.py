from typing import Protocol

from sqlalchemy import delete
from sqlalchemy.orm import Session

from kda.features.knowledge_graph.junyi import ExerciseTable
from kda.features.knowledge_graph.models import KnowledgeComponentRow, PrerequisiteEdgeRow


class KnowledgeGraphRepository(Protocol):
    def replace_all(self, table: ExerciseTable) -> None:
        """Persist the exercise table as the complete prerequisite structure."""

    def component_count(self) -> int: ...

    def edge_count(self) -> int: ...


class SqlAlchemyKnowledgeGraphRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def replace_all(self, table: ExerciseTable) -> None:
        # Ingestion is defined as re-runnable from clean, so the previous structure is
        # removed rather than merged. Edges go first because they reference components.
        self._session.execute(delete(PrerequisiteEdgeRow))
        self._session.execute(delete(KnowledgeComponentRow))
        self._session.flush()

        self._session.add_all(
            KnowledgeComponentRow(
                id=exercise.component_id, topic=exercise.topic, area=exercise.area
            )
            for exercise in table.exercises
        )
        self._session.flush()

        self._session.add_all(
            PrerequisiteEdgeRow(prerequisite_id=edge.prerequisite, dependent_id=edge.dependent)
            for edge in table.edges()
        )
        self._session.flush()

    def component_count(self) -> int:
        return int(self._session.query(KnowledgeComponentRow).count())

    def edge_count(self) -> int:
        return int(self._session.query(PrerequisiteEdgeRow).count())
