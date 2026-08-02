"""The Concept Bank: what a learner has demonstrably mastered, and what it seeds next time.

A diagnostic session produces evidence about a person. Discarding it at the end of the
session means every return visit starts from population priors, which is exactly the
degradation observed when a session runs out of probe budget: the answer collapses to the
average learner's answer. The bank is what stops that happening twice.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

import structlog

from kda.domain import KnowledgeComponentId, Probability
from kda.features.backward_tracing import Evidence
from kda.features.diagnostics import ComponentAssessment
from kda.features.mastery.posterior import BktParameters

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class ConceptBankEntry:
    student_id: str
    component: KnowledgeComponentId
    posterior: Probability
    mastered: bool
    # On the way in, what one session served. On the way out of the repository, the running
    # total across every session, because that total is the offset the next session starts
    # from. The repository accumulates it rather than replacing it; see its `upsert_all`.
    probes_served: int
    evidence: Evidence
    confirmed_at: datetime

    def render(self) -> str:
        verdict = "mastered" if self.mastered else "not mastered"
        return (
            f"{self.component} {self.posterior} {verdict} "
            f"({self.probes_served} probe(s), {self.evidence.value})"
        )


class ConceptBankRepository(Protocol):
    def upsert_all(self, entries: Iterable[ConceptBankEntry]) -> None: ...

    def for_student(self, student_id: str) -> dict[KnowledgeComponentId, ConceptBankEntry]: ...


def entries_from_session(
    student_id: str,
    assessments: Sequence[ComponentAssessment],
    threshold: Probability,
    now: datetime | None = None,
) -> tuple[ConceptBankEntry, ...]:
    """Bank only what the session actually observed.

    An assessment that served no probes carries no evidence about this learner — its
    posterior is still the population prior — so banking it would manufacture a record of
    knowledge nobody demonstrated. Those are skipped.
    """
    confirmed_at = now or datetime.now(UTC)
    return tuple(
        ConceptBankEntry(
            student_id=student_id,
            component=assessment.component,
            posterior=assessment.posterior,
            mastered=assessment.posterior.exceeds(threshold),
            probes_served=assessment.probes_served,
            evidence=assessment.evidence,
            confirmed_at=confirmed_at,
        )
        for assessment in assessments
        if assessment.probes_served > 0
    )


def probes_already_served(
    banked: Mapping[KnowledgeComponentId, ConceptBankEntry],
) -> dict[tuple[str, KnowledgeComponentId], int]:
    """How many opportunities each banked component has already consumed.

    Handed to `ReplayProbeSource` so a returning learner is asked something new rather than
    re-shown attempts whose evidence is already in their prior. Without this the same
    responses are counted twice and confidence inflates silently.
    """
    return {
        (entry.student_id, component): entry.probes_served for component, entry in banked.items()
    }


def seed_priors(
    parameters: Mapping[KnowledgeComponentId, BktParameters],
    banked: Mapping[KnowledgeComponentId, ConceptBankEntry],
) -> dict[KnowledgeComponentId, BktParameters]:
    """Replace P(L0) with what this learner last demonstrated, leaving the rest alone.

    Only the prior moves. Learn, guess and slip describe the component and the population,
    not the individual, and rewriting them from one learner's session would be fitting a
    model to a single person on a handful of observations.
    """
    seeded = dict(parameters)
    for component, entry in banked.items():
        existing = seeded.get(component)
        if existing is None:
            continue
        seeded[component] = BktParameters(
            prior=entry.posterior,
            learns=existing.learns,
            guesses=existing.guesses,
            slips=existing.slips,
        )
    logger.info("priors_seeded_from_bank", components=len(banked))
    return seeded
