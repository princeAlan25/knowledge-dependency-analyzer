"""What the routers need, assembled once and cached.

The prerequisite graph and the fitted parameters are read-mostly and expensive to build, so
they are loaded on first use rather than per request. `reset_state` exists so a test can
rebuild them against its own database.
"""

from functools import lru_cache

from kda.domain import KnowledgeComponentId, Probability
from kda.features.backward_tracing import BackwardTracer
from kda.features.knowledge_graph import PrerequisiteEdge, PrerequisiteGraph
from kda.features.knowledge_graph.models import KnowledgeComponentRow, PrerequisiteEdgeRow
from kda.features.mastery.provider import StoredParameterMasteryProvider
from kda.features.mastery.repository import (
    SqlAlchemyMasteryParameterRepository,
    StoredParameters,
    pool_parameters,
)
from kda.platform.config import get_settings
from kda.platform.database import session_scope


@lru_cache(maxsize=1)
def get_graph() -> PrerequisiteGraph:
    """The persisted graph, not the CSV: the API serves what was ingested."""
    with session_scope() as session:
        components = [row.id for row in session.query(KnowledgeComponentRow).all()]
        edges = [
            PrerequisiteEdge(prerequisite=row.prerequisite_id, dependent=row.dependent_id)  # type: ignore[arg-type]
            for row in session.query(PrerequisiteEdgeRow).all()
        ]
    return PrerequisiteGraph(components=components, edges=edges)  # type: ignore[arg-type]


@lru_cache(maxsize=1)
def get_parameters() -> dict[KnowledgeComponentId, StoredParameters]:
    with session_scope() as session:
        return dict(SqlAlchemyMasteryParameterRepository(session).load_all())


def get_tracer() -> BackwardTracer:
    stored = get_parameters()
    fitted = {c: s.parameters for c, s in stored.items() if s.source == "fitted"}
    pooled = pool_parameters(fitted)
    provider = StoredParameterMasteryProvider(stored=stored, pooled=pooled)
    return BackwardTracer(
        graph=get_graph(),
        mastery=provider,
        threshold=Probability(get_settings().mastery_threshold),
    )


def reset_state() -> None:
    get_graph.cache_clear()
    get_parameters.cache_clear()
