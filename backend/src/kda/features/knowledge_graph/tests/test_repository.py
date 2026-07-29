from collections.abc import Iterator

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from kda.domain import KnowledgeComponentId
from kda.features.knowledge_graph import ExerciseTable, JunyiExercise
from kda.features.knowledge_graph.models import KnowledgeComponentRow, PrerequisiteEdgeRow
from kda.features.knowledge_graph.repository import SqlAlchemyKnowledgeGraphRepository
from kda.platform.database import Base, get_engine

pytestmark = pytest.mark.requires_database


def exercise(name: str, *prerequisites: str) -> JunyiExercise:
    return JunyiExercise(
        component_id=KnowledgeComponentId(name),
        prerequisites=tuple(KnowledgeComponentId(p) for p in prerequisites),
        topic="arithmetic",
        area="math",
    )


def store(repository: SqlAlchemyKnowledgeGraphRepository, *exercises: JunyiExercise) -> None:
    table = ExerciseTable(exercises=exercises)
    repository.replace_all(exercises=table.exercises, edges=table.edges())


@pytest.fixture
def session() -> Iterator[Session]:
    engine = get_engine()
    # The schema is created directly rather than through Alembic so the test does not depend
    # on migration history; the migration itself is exercised by `alembic upgrade head`.
    Base.metadata.create_all(engine)
    with Session(engine) as open_session:
        yield open_session
        open_session.rollback()
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE prerequisite_edge, knowledge_component CASCADE"))


def test_round_trips_components_and_edges(session: Session) -> None:
    repository = SqlAlchemyKnowledgeGraphRepository(session)
    store(repository, exercise("a"), exercise("b", "a"), exercise("c", "b"))

    assert repository.component_count() == 3
    assert repository.edge_count() == 2

    stored = session.get(KnowledgeComponentRow, "b")
    assert stored is not None
    assert stored.topic == "arithmetic"
    assert stored.area == "math"


def test_replace_all_is_idempotent(session: Session) -> None:
    repository = SqlAlchemyKnowledgeGraphRepository(session)
    store(repository, exercise("a"), exercise("b", "a"))
    store(repository, exercise("a"), exercise("b", "a"))

    assert repository.component_count() == 2
    assert repository.edge_count() == 1


def test_replace_all_removes_components_absent_from_the_new_table(session: Session) -> None:
    repository = SqlAlchemyKnowledgeGraphRepository(session)
    store(repository, exercise("a"), exercise("b", "a"))
    store(repository, exercise("c"))

    assert repository.component_count() == 1
    assert repository.edge_count() == 0
    assert session.get(KnowledgeComponentRow, "a") is None


def test_edges_reference_stored_components(session: Session) -> None:
    repository = SqlAlchemyKnowledgeGraphRepository(session)
    store(repository, exercise("a"), exercise("b", "a"))

    edge = session.query(PrerequisiteEdgeRow).one()
    assert edge.prerequisite_id == "a"
    assert edge.dependent_id == "b"


def test_only_the_edges_given_are_stored(session: Session) -> None:
    """Excluded edges are filtered upstream, so the repository must not re-derive them."""
    repository = SqlAlchemyKnowledgeGraphRepository(session)
    repository.replace_all(exercises=(exercise("a"), exercise("b", "a")), edges=())

    assert repository.component_count() == 2
    assert repository.edge_count() == 0
