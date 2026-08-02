import pytest
from sqlalchemy.orm import Session

from kda.domain import KnowledgeComponentId
from kda.features.knowledge_graph import ExerciseTable, JunyiExercise
from kda.features.knowledge_graph.models import KnowledgeComponentRow, PrerequisiteEdgeRow
from kda.features.knowledge_graph.repository import SqlAlchemyKnowledgeGraphRepository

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
def session(db_session: Session) -> Session:
    """The throwaway test database, never the working one. See backend/conftest.py."""
    return db_session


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


def test_the_persisted_structure_loads_back_as_a_graph(session: Session) -> None:
    repository = SqlAlchemyKnowledgeGraphRepository(session)
    store(repository, exercise("a"), exercise("b", "a"), exercise("c", "b"))

    graph = repository.load_graph()

    assert graph.components == (
        KnowledgeComponentId("a"),
        KnowledgeComponentId("b"),
        KnowledgeComponentId("c"),
    )
    assert graph.direct_prerequisites(KnowledgeComponentId("c")) == (KnowledgeComponentId("b"),)
    assert graph.ancestors(KnowledgeComponentId("c")) == (
        KnowledgeComponentId("a"),
        KnowledgeComponentId("b"),
    )


def test_a_graph_with_no_edges_still_loads(session: Session) -> None:
    repository = SqlAlchemyKnowledgeGraphRepository(session)
    repository.replace_all(exercises=(exercise("a"), exercise("b")), edges=())

    graph = repository.load_graph()

    assert len(graph) == 2
    assert graph.edges == ()


def test_only_the_edges_given_are_stored(session: Session) -> None:
    """Excluded edges are filtered upstream, so the repository must not re-derive them."""
    repository = SqlAlchemyKnowledgeGraphRepository(session)
    repository.replace_all(exercises=(exercise("a"), exercise("b", "a")), edges=())

    assert repository.component_count() == 2
    assert repository.edge_count() == 0
