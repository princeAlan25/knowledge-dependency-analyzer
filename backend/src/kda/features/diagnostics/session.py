"""An adaptive diagnostic session: probe at each visited component, then decide.

The tracer is untouched. Probing satisfies the same `MasteryProvider` protocol the tracer
already depends on, so when it asks for mastery at a component this asks the learner instead
of reading a stored prior. Selection stays behind the protocol and the traversal stays
ignorant of it, which is what keeps the two testable apart.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field

import structlog

from kda.domain import KnowledgeComponentId, Probability
from kda.features.backward_tracing import Evidence, MasteryEvidence
from kda.features.diagnostics.probes import Probe, ProbeSource
from kda.features.mastery.posterior import BktParameters, observe
from kda.features.mastery.repository import POOLED, StoredParameters

logger = structlog.get_logger(__name__)

# A learner will not sit through an unbounded interview. The budget is what makes the
# diagnostic usable rather than merely correct, and Phase 9 reports probes-to-halt against it.
DEFAULT_SESSION_BUDGET = 30
DEFAULT_PROBES_PER_COMPONENT = 5


@dataclass(frozen=True, slots=True)
class ComponentAssessment:
    component: KnowledgeComponentId
    prior: Probability
    posterior: Probability
    probes_served: int
    evidence: Evidence
    exhausted: bool


@dataclass
class SessionRecord:
    """What the session asked and what it concluded, in the order it happened."""

    student_id: str
    assessments: list[ComponentAssessment] = field(default_factory=list)
    probes_served: int = 0
    budget_exhausted: bool = False

    def render(self) -> str:
        lines = [f"session for {self.student_id}: {self.probes_served} probe(s) served"]
        for assessment in self.assessments:
            lines.append(
                f"  {assessment.component} {assessment.prior} -> {assessment.posterior} "
                f"after {assessment.probes_served} probe(s) [{assessment.evidence.value}]"
                + (" (exhausted)" if assessment.exhausted else "")
            )
        if self.budget_exhausted:
            lines.append("  budget exhausted; remaining components answered from priors alone")
        return "\n".join(lines)


class ProbingMasteryProvider:
    """Answers the tracer's mastery question by asking the learner.

    Probes a component until its posterior clears the threshold, its probes run out, or a
    limit is hit. A component that clears early costs fewer questions, which is the whole
    point of making the diagnostic adaptive rather than fixed-length.
    """

    def __init__(
        self,
        stored: Mapping[KnowledgeComponentId, StoredParameters],
        pooled: BktParameters,
        probes: ProbeSource,
        threshold: Probability,
        student_id: str,
        budget: int = DEFAULT_SESSION_BUDGET,
        per_component: int = DEFAULT_PROBES_PER_COMPONENT,
    ) -> None:
        self._stored = stored
        self._pooled = pooled
        self._probes = probes
        self._threshold = threshold
        self._budget = budget
        self._per_component = per_component
        self.record = SessionRecord(student_id=student_id)

    def mastery(self, student_id: str, component: KnowledgeComponentId) -> MasteryEvidence:
        parameters, evidence = self._parameters_for(component)
        posterior = parameters.prior
        prior = posterior
        served = 0
        exhausted = False

        while served < self._per_component:
            if self.record.probes_served >= self._budget:
                self.record.budget_exhausted = True
                break
            probe: Probe | None = self._probes.next_probe(student_id, component, served)
            if probe is None:
                exhausted = True
                break

            response = self._probes.respond(student_id, probe)
            posterior = observe(posterior, parameters, response.correct)
            served += 1
            self.record.probes_served += 1

            # Asking again once the verdict is already clear spends the learner's patience
            # for nothing; the walk only needs to know which side of the threshold this is.
            if posterior.exceeds(self._threshold):
                break

        self.record.assessments.append(
            ComponentAssessment(
                component=component,
                prior=prior,
                posterior=posterior,
                probes_served=served,
                evidence=evidence,
                exhausted=exhausted,
            )
        )
        logger.info(
            "component_probed",
            student_id=student_id,
            component=component,
            probes=served,
            prior=prior.value,
            posterior=posterior.value,
            evidence=evidence.value,
            discriminability=parameters.discriminability.value,
        )
        return MasteryEvidence(
            posterior=posterior,
            evidence=evidence,
            discriminability=parameters.discriminability,
        )

    def _parameters_for(self, component: KnowledgeComponentId) -> tuple[BktParameters, Evidence]:
        found = self._stored.get(component)
        if found is None:
            return self._pooled, Evidence.POOLED
        return found.parameters, Evidence.POOLED if found.source == POOLED else Evidence.FITTED
