"""Run one diagnostic session against real data, bank it, and show what happened.

    uv run --project backend python -m kda.cli.session \\
        --student s1 --failed-component multiplying_fractions

Run the same command twice and the second session starts from the priors the first one
established, asks about opportunities the first one did not consume, and generally halts
somewhere else. That is the whole Concept Bank argument, made visible in one command.

It also exists to close a gap in the record. The fix that carries probe ordinals across
sessions is covered by unit tests, but the real returning-learner run that exposed the
double-counting was never repeated after the fix, so nothing demonstrated end to end that the
numbers move as they should. This makes that run repeatable rather than something reconstructed
by hand each time, and gives Phase 10 a demonstration that does not depend on a live database
of the moment.

`--dry-run` skips the write, for showing a session without changing what the next one sees.
"""

import argparse
import sys
from collections.abc import Mapping
from uuid import uuid4

import structlog

from kda.domain import KnowledgeComponentId, Probability
from kda.features.backward_tracing import BackwardTracer
from kda.features.concept_bank.bank import (
    ConceptBankEntry,
    entries_from_session,
    probes_already_served,
    seed_priors,
)
from kda.features.concept_bank.journey import observations_from_session
from kda.features.concept_bank.repository import SqlAlchemyConceptBankRepository
from kda.features.diagnostics.probes import ReplayProbeSource
from kda.features.diagnostics.session import (
    DEFAULT_PROBES_PER_COMPONENT,
    DEFAULT_SESSION_BUDGET,
    ProbingMasteryProvider,
)
from kda.features.knowledge_graph.repository import SqlAlchemyKnowledgeGraphRepository
from kda.features.mastery.attempts import AttemptLog
from kda.features.mastery.repository import (
    FITTED,
    SqlAlchemyMasteryParameterRepository,
    StoredParameters,
    pool_parameters,
)
from kda.platform.config import get_settings
from kda.platform.database import session_scope
from kda.platform.logging import configure_logging

logger = structlog.get_logger(__name__)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--student", required=True)
    parser.add_argument("--failed-component", required=True)
    parser.add_argument("--parquet", default="data/raw/junyi_problem_log.parquet")
    parser.add_argument("--budget", type=int, default=DEFAULT_SESSION_BUDGET)
    parser.add_argument("--probes-per-component", type=int, default=DEFAULT_PROBES_PER_COMPONENT)
    parser.add_argument("--dry-run", action="store_true", help="do not write to the bank")
    arguments = parser.parse_args(argv)

    configure_logging(force_console=True)
    settings = get_settings()
    threshold = Probability(settings.mastery_threshold)
    student = arguments.student
    failed = KnowledgeComponentId(arguments.failed_component)

    log = AttemptLog.from_parquet(arguments.parquet)
    responses = log.responses_for(student)
    if not responses:
        sys.stderr.write(
            f"the log holds no attempts for {student!r}. "
            "Pick a learner who appears in the reduced problem log.\n"
        )
        return 2

    with session_scope() as session:
        graph = SqlAlchemyKnowledgeGraphRepository(session).load_graph()
        stored = dict(SqlAlchemyMasteryParameterRepository(session).load_all())
        banked = SqlAlchemyConceptBankRepository(session).for_student(student)

    if failed not in graph:
        sys.stderr.write(f"{failed!r} is not a component in the ingested graph.\n")
        return 2

    fitted = {c: entry.parameters for c, entry in stored.items() if entry.source == FITTED}
    if not fitted:
        sys.stderr.write("no fitted parameters are stored; run the fit first.\n")
        return 2

    seeded = seed_priors({c: e.parameters for c, e in stored.items()}, banked)
    parameters = {
        component: StoredParameters(
            component=component,
            parameters=seeded[component],
            source=entry.source,
            students=entry.students,
            opportunities=entry.opportunities,
        )
        for component, entry in stored.items()
    }

    probes = ReplayProbeSource(responses, already_served=probes_already_served(banked))
    provider = ProbingMasteryProvider(
        stored=parameters,
        pooled=pool_parameters(fitted),
        probes=probes,
        threshold=threshold,
        student_id=student,
        budget=arguments.budget,
        per_component=arguments.probes_per_component,
    )
    result = BackwardTracer(
        graph=graph,
        mastery=provider,
        threshold=threshold,
        weak_discriminability=Probability(settings.weak_discriminability),
    ).trace(student, failed)

    entries = entries_from_session(student, provider.record.assessments, threshold)
    observations = observations_from_session(provider.record.assessments, threshold)
    session_id = uuid4().hex

    if not arguments.dry_run:
        with session_scope() as session:
            repository = SqlAlchemyConceptBankRepository(session)
            # Both, together. The entry says where the learner now stands and seeds their next
            # prior; the observations say how they got there. One without the other loses
            # either the history or the ability to seed.
            repository.upsert_all(entries)
            repository.record_assessments(student, session_id, observations)

    sys.stdout.write(f"\n{_banked_before(banked)}\n\n")
    sys.stdout.write(f"{result.explain()}\n\n")
    sys.stdout.write(f"{provider.record.render()}\n\n")

    # Printed because the alternative is inferring it. If ordinals did not carry across
    # sessions, a returning learner would be re-shown the attempts they were already assessed
    # on: the posterior would still look arithmetically fine while its inputs stopped being
    # independent. This line is what makes the second run visibly ask something new.
    sys.stdout.write("opportunities left after this session:\n")
    for assessment in provider.record.assessments:
        remaining = probes.remaining(student, assessment.component)
        sys.stdout.write(f"  {assessment.component}: {remaining} unseen\n")
    sys.stdout.write("\n")

    sys.stdout.write(f"banking {len(entries)} entr(ies)")
    sys.stdout.write(" (dry run, nothing written)\n" if arguments.dry_run else "\n")
    for entry in entries:
        sys.stdout.write(f"  {entry.render()}\n")
    return 0


def _banked_before(banked: Mapping[KnowledgeComponentId, ConceptBankEntry]) -> str:
    if not banked:
        return "concept bank: empty, so this session starts from population priors"
    return (
        f"concept bank: {len(banked)} component(s) already known for this learner, "
        "seeding priors and skipping opportunities already consumed"
    )


if __name__ == "__main__":
    sys.exit(main())
