"""What the routers need, assembled once and cached.

The prerequisite graph and the fitted parameters are read-mostly and expensive to build, so
they are loaded on first use rather than per request. `reset_state` exists so a test can
rebuild them against its own database.
"""

from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import replace
from functools import lru_cache
from pathlib import Path
from uuid import uuid4

from kda.domain import KnowledgeComponentId, Probability
from kda.features.backward_tracing import BackwardTracer, TraceStep
from kda.features.concept_bank import (
    ConceptBankEntry,
    SqlAlchemyConceptBankRepository,
    seed_priors,
)
from kda.features.concept_bank.bank import entries_from_session, probes_already_served
from kda.features.concept_bank.journey import (
    UNCLASSIFIED,
    ComponentPlacement,
    LearnerJourney,
    LearnerSummary,
    build_journey,
    observations_from_session,
)
from kda.features.concept_bank.router import BankReader, JourneyReader, LearnerLister
from kda.features.curriculum_authoring.repository import (
    CurriculumRepository,
    SqlAlchemyCurriculumRepository,
)
from kda.features.diagnostics.probes import ReplayProbeSource
from kda.features.diagnostics.session import ProbingMasteryProvider
from kda.features.explanations import LanguageModelExplainer
from kda.features.knowledge_graph import PrerequisiteGraph, SqlAlchemyKnowledgeGraphRepository
from kda.features.knowledge_graph.errors import ComponentNotInGraphError
from kda.features.learners import (
    ConceptEvidence,
    ConceptVerdict,
    DiagnosisOutcome,
    DiagnosisRunner,
    EvidenceReader,
    LearnerRepository,
    Mark,
    MarkBounds,
    MarkBoundsReader,
    NoRecordedEvidenceError,
    SqlAlchemyLearnerRepository,
)
from kda.features.learners.marks import expand, extremes
from kda.features.mastery.posterior import trace
from kda.features.mastery.provider import StoredParameterMasteryProvider
from kda.features.mastery.repository import (
    FITTED,
    SqlAlchemyMasteryParameterRepository,
    StoredParameters,
    pool_parameters,
)
from kda.platform.config import get_settings
from kda.platform.database import session_scope
from kda.platform.llm import build_client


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


@lru_cache(maxsize=1)
def _placement() -> dict[KnowledgeComponentId, ComponentPlacement]:
    """Where each component sits in the dataset's own classification.

    Cached with the graph and the parameters: this is ingested metadata that changes only when
    ingestion runs again, unlike the learner's own history.
    """
    with session_scope() as session:
        metadata = SqlAlchemyKnowledgeGraphRepository(session).load_metadata()
    return {
        entry.component: ComponentPlacement(
            area=entry.area or UNCLASSIFIED,
            topic=entry.topic or UNCLASSIFIED,
        )
        for entry in metadata
    }


def _read_journey(student_id: str) -> tuple[LearnerJourney, int]:
    with session_scope() as session:
        repository = SqlAlchemyConceptBankRepository(session)
        assessments = repository.assessments_for(student_id)
        banked = len(repository.for_student(student_id))
    return build_journey(student_id, assessments, _placement()), banked


def get_journey_reader() -> JourneyReader:
    return _read_journey


def _known_learners() -> Sequence[LearnerSummary]:
    with session_scope() as session:
        return SqlAlchemyConceptBankRepository(session).known_students()


def get_learner_lister() -> LearnerLister:
    return _known_learners


def get_evaluation_results_dir() -> Path:
    """Not cached: an evaluation run started from a terminal should appear on a page refresh.

    The directory is read on every request, which costs a directory listing and a few JSON
    parses. That is the right trade for a screen whose whole purpose is to show what the last
    run produced.
    """
    return get_settings().evaluation_results_dir


def get_learner_repository() -> Iterator[LearnerRepository]:
    """A repository per request, on its own session, for the same reason as the curriculum's.

    Registrations and recorded attempts are written as a teacher works, so unlike the graph
    and the parameters this is not read-mostly.
    """
    with session_scope() as session:
        yield SqlAlchemyLearnerRepository(session)


def get_reserved_codes() -> frozenset[str]:
    """Identifiers already answering to something, which a new registration must not reuse.

    The dataset's own learners hold Concept Bank entries without ever having been registered.
    Registering over one would merge a real child's evidence with a dataset learner's in the
    same rows, and nothing would raise - the posteriors would simply stop being about either.

    Read live rather than cached: the set grows whenever a session banks, and a stale copy
    would let exactly the collision this exists to prevent through.
    """
    with session_scope() as session:
        return frozenset(
            summary.student_id
            for summary in SqlAlchemyConceptBankRepository(session).known_students()
        )


@lru_cache(maxsize=1)
def get_known_components() -> frozenset[str]:
    """Concept identifiers a recorded attempt may name.

    Checked before the write rather than left to the foreign key. The constraint does catch a
    bad identifier, but as an IntegrityError reaching the caller as a 500 with a database
    traceback, which tells a teacher who mistyped a concept name nothing. Cached with the
    graph, since it is the same data and changes only when ingestion runs again.
    """
    return frozenset(str(component) for component in get_graph().components)


def _evidence_for(code: str) -> Sequence[ConceptEvidence]:
    """What has been recorded for this learner, against what earlier sessions consumed."""
    with session_scope() as session:
        attempts = SqlAlchemyLearnerRepository(session).attempts_for(code)
        banked = SqlAlchemyConceptBankRepository(session).for_student(code)

    consumed = probes_already_served(banked)
    recorded: dict[KnowledgeComponentId, list[bool]] = {}
    for attempt in attempts:
        recorded.setdefault(attempt.component, []).append(attempt.correct)

    return [
        ConceptEvidence(
            component=str(component),
            recorded=len(outcomes),
            correct=sum(1 for correct in outcomes if correct),
            consumed=consumed.get((code, component), 0),
        )
        for component, outcomes in sorted(recorded.items())
    ]


def get_evidence_reader() -> EvidenceReader:
    return _evidence_for


def run_recorded_diagnosis(
    *,
    code: str,
    failed_component: str,
    budget: int,
    probes_per_component: int,
    dry_run: bool,
) -> DiagnosisOutcome:
    """One diagnostic session driven by a learner's recorded answers.

    This is the same pipeline the session CLI runs, with one substitution: the probe source
    replays what a teacher typed in rather than what the Junyi log holds. Everything after
    that point - the BKT update, the walk, the halt, the bank write, the journey entry - is
    the code path the dataset-backed sessions already use, so there is no second
    implementation to keep in step.
    """
    settings = get_settings()
    threshold = Probability(settings.mastery_threshold)
    failed = KnowledgeComponentId(failed_component)

    graph = get_graph()
    if failed not in graph:
        raise ComponentNotInGraphError(failed)

    with session_scope() as session:
        responses = SqlAlchemyLearnerRepository(session).responses_for(code)
        banked = SqlAlchemyConceptBankRepository(session).for_student(code)

    if not responses:
        raise NoRecordedEvidenceError(code)

    stored = get_parameters()
    fitted = {c: entry.parameters for c, entry in stored.items() if entry.source == FITTED}
    seeded = seed_priors({c: e.parameters for c, e in stored.items()}, banked)
    parameters = {
        component: replace(entry, parameters=seeded[component])
        for component, entry in stored.items()
    }

    probes = ReplayProbeSource(responses, already_served=probes_already_served(banked))
    provider = ProbingMasteryProvider(
        stored=parameters,
        pooled=pool_parameters(fitted),
        probes=probes,
        threshold=threshold,
        student_id=code,
        budget=budget,
        per_component=probes_per_component,
    )
    result = BackwardTracer(
        graph=graph,
        mastery=provider,
        threshold=threshold,
        weak_discriminability=Probability(settings.weak_discriminability),
    ).trace(code, failed)

    session_id = uuid4().hex
    if not dry_run:
        entries = entries_from_session(code, provider.record.assessments, threshold)
        observations = observations_from_session(provider.record.assessments, threshold)
        with session_scope() as session:
            repository = SqlAlchemyConceptBankRepository(session)
            # Both together: the entry says where the learner now stands and seeds their next
            # prior; the observations say how they got there. One without the other loses
            # either the history or the ability to seed.
            repository.upsert_all(entries)
            repository.record_assessments(code, session_id, observations)

    weak_by_component = {step.component: step for step in result.steps}
    return DiagnosisOutcome(
        code=code,
        failed_component=str(failed),
        halt_reason=result.halt_reason.value,
        gap_component=None if result.gap is None else str(result.gap),
        threshold=threshold.value,
        visited=result.visited,
        probes_served=provider.record.probes_served,
        budget_exhausted=provider.record.budget_exhausted,
        weak_verdicts=len(result.weak_steps),
        gap_is_weak=result.gap_is_weak,
        session_id=session_id,
        banked=not dry_run,
        steps=tuple(
            ConceptVerdict(
                component=str(assessment.component),
                prior=assessment.prior.value,
                posterior=assessment.posterior.value,
                mastered=assessment.posterior.exceeds(threshold),
                probes_served=assessment.probes_served,
                evidence=assessment.evidence.value,
                discriminability=_discriminability_of(weak_by_component, assessment.component),
                weak=_is_weak(weak_by_component, assessment.component),
                ran_out_of_evidence=assessment.exhausted,
            )
            for assessment in provider.record.assessments
        ),
    )


def _discriminability_of(
    steps: Mapping[KnowledgeComponentId, TraceStep], component: KnowledgeComponentId
) -> float:
    step = steps.get(component)
    return 1.0 if step is None else step.discriminability.value


def _is_weak(
    steps: Mapping[KnowledgeComponentId, TraceStep], component: KnowledgeComponentId
) -> bool:
    step = steps.get(component)
    return False if step is None else step.weak


def get_diagnosis_runner() -> DiagnosisRunner:
    return run_recorded_diagnosis


def _mark_bounds(code: str, marks: Sequence[Mark]) -> Sequence[MarkBounds]:
    """What each mark could imply, given the fitted parameters of its own concept.

    Three traces per mark: the two orderings that bracket the range, and the evenly spread one
    the system will actually use. The extremes are two traces rather than one per permutation
    because correct-answers-first always minimises and correct-answers-last always maximises -
    checked over 300 random non-degenerate parameter sets and every ordering of each.

    Priors are seeded from the Concept Bank, so the range reported is the one this learner
    would actually get, not the one an unknown learner would.
    """
    stored = get_parameters()
    fitted = {c: entry.parameters for c, entry in stored.items() if entry.source == FITTED}
    pooled = pool_parameters(fitted)

    with session_scope() as session:
        banked = SqlAlchemyConceptBankRepository(session).for_student(code)
    seeded = seed_priors({c: e.parameters for c, e in stored.items()}, banked)

    results: list[MarkBounds] = []
    for mark in marks:
        found = stored.get(mark.component)
        parameters = pooled if found is None else seeded[mark.component]
        # min and max of the two, rather than assuming which bunched ordering is the lower.
        # It is usually correct-first, but not when guess and slip are both zero - see the
        # note in marks.extremes. Taking both costs nothing and cannot be labelled backwards.
        bunched = [trace(parameters, ordering).value for ordering in extremes(mark)]
        results.append(
            MarkBounds(
                component=str(mark.component),
                score=mark.score,
                out_of=mark.out_of,
                lowest=min(bunched),
                highest=max(bunched),
                assumed=trace(parameters, expand(mark)).value,
            )
        )
    return results


def get_mark_bounds_reader() -> MarkBoundsReader:
    return _mark_bounds


@lru_cache(maxsize=1)
def get_explainer() -> LanguageModelExplainer:
    """One client for the gateway, reused across requests.

    Cached like the graph rather than built per call: an httpx client pools connections, and a
    new one per button press would open a socket each time for a feature nobody is obliged to
    use. Nothing here reaches the gateway until `explain` is called, so a missing OmniRoute
    costs nothing at startup.
    """
    settings = get_settings()
    return LanguageModelExplainer(
        client=build_client(
            base_url=str(settings.llm_base_url),
            api_key=settings.llm_api_key.get_secret_value(),
            timeout_seconds=settings.llm_timeout_seconds,
        ),
        model=settings.llm_model,
        temperature=settings.llm_temperature,
    )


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
