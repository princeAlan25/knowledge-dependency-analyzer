"""What the routers need, assembled once and cached.

The prerequisite graph and the fitted parameters are read-mostly and expensive to build, so
they are loaded on first use rather than per request. `reset_state` exists so a test can
rebuild them against its own database.
"""

from collections.abc import Callable, Iterator, Mapping
from dataclasses import replace
from functools import lru_cache

from kda.domain import KnowledgeComponentId, Probability
from kda.features.backward_tracing import BackwardTracer
from kda.features.concept_bank import (
    ConceptBankEntry,
    SqlAlchemyConceptBankRepository,
    seed_priors,
)
from kda.features.concept_bank.router import BankReader
from kda.features.curriculum_authoring.repository import (
    CurriculumRepository,
    SqlAlchemyCurriculumRepository,
)
from kda.features.knowledge_graph import PrerequisiteGraph, SqlAlchemyKnowledgeGraphRepository
from kda.features.mastery.provider import StoredParameterMasteryProvider
from kda.features.mastery.repository import (
    FITTED,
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
        return SqlAlchemyKnowledgeGraphRepository(session).load_graph()


@lru_cache(maxsize=1)
def get_parameters() -> dict[KnowledgeComponentId, StoredParameters]:
    with session_scope() as session:
        return dict(SqlAlchemyMasteryParameterRepository(session).load_all())


def _read_bank(student_id: str) -> Mapping[KnowledgeComponentId, ConceptBankEntry]:
    """Not cached, unlike the graph and the parameters: this changes with every session."""
    with session_scope() as session:
        return SqlAlchemyConceptBankRepository(session).for_student(student_id)


def get_bank_reader() -> BankReader:
    return _read_bank


def get_curriculum_repository() -> Iterator[CurriculumRepository]:
    """A repository per request, on its own session.

    A generator dependency rather than a cached value: reviews are written as a lecturer
    works, so unlike the graph and the parameters this is not read-mostly. `session_scope`
    commits when the request finishes and rolls back if it raised, so a failed review leaves
    nothing half-written.
    """
    with session_scope() as session:
        yield SqlAlchemyCurriculumRepository(session)


def tracer_for(student_id: str) -> BackwardTracer:
    """A tracer that starts from what this learner has already demonstrated.

    Built per request rather than cached, because the priors it starts from are the learner's.
    A single shared tracer would run every trace from population priors and report that a
    returning learner knows nothing — contradicting the Concept Bank entries the same
    dashboard displays beside it, and quietly discarding the evidence Phase 5 exists to keep.
    """
    stored = get_parameters()
    fitted = {c: s.parameters for c, s in stored.items() if s.source == FITTED}
    seeded = seed_priors({c: s.parameters for c, s in stored.items()}, _read_bank(student_id))

    settings = get_settings()
    return BackwardTracer(
        graph=get_graph(),
        mastery=StoredParameterMasteryProvider(
            stored={
                component: replace(entry, parameters=seeded[component])
                for component, entry in stored.items()
            },
            pooled=pool_parameters(fitted),
        ),
        threshold=Probability(settings.mastery_threshold),
        weak_discriminability=Probability(settings.weak_discriminability),
    )


def get_tracer_factory() -> Callable[[str], BackwardTracer]:
    return tracer_for


def reset_state() -> None:
    get_graph.cache_clear()
    get_parameters.cache_clear()
