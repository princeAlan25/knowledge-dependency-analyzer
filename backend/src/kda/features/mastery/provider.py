"""Supplies the backward tracer with a learner's posterior at a component.

Lives in the mastery slice and is consumed through the tracer's `MasteryProvider` protocol,
so `backward_tracing` depends on the shape of the answer rather than on how it is produced.
"""

from collections.abc import Mapping, Sequence

from kda.domain import KnowledgeComponentId, Probability
from kda.features.backward_tracing import Evidence, MasteryEvidence
from kda.features.mastery.posterior import BktParameters, trace
from kda.features.mastery.repository import POOLED, StoredParameters


class StoredParameterMasteryProvider:
    """Posterior from the learner's own responses, seeded by each component's P(L0).

    A component with no stored parameters at all falls back to the pooled set, and a learner
    with no responses at that component simply keeps the prior — which is the honest answer
    before any probe has been served.
    """

    def __init__(
        self,
        stored: Mapping[KnowledgeComponentId, StoredParameters],
        pooled: BktParameters,
        responses: Mapping[tuple[str, KnowledgeComponentId], Sequence[bool]] | None = None,
    ) -> None:
        self._stored = stored
        self._pooled = pooled
        self._responses = responses or {}

    def mastery(self, student_id: str, component: KnowledgeComponentId) -> MasteryEvidence:
        found = self._stored.get(component)
        if found is None:
            parameters = self._pooled
            evidence = Evidence.POOLED
        else:
            parameters = found.parameters
            evidence = Evidence.POOLED if found.source == POOLED else Evidence.FITTED

        responses = self._responses.get((student_id, component), ())
        posterior = trace(parameters, responses)
        return MasteryEvidence(
            posterior=posterior,
            evidence=evidence,
            discriminability=parameters.discriminability,
        )


class FixedMasteryProvider:
    """Posteriors supplied directly, for demonstrations and for seeded scenarios."""

    def __init__(
        self,
        posteriors: Mapping[KnowledgeComponentId, float],
        default: float,
        evidence: Evidence = Evidence.FITTED,
    ) -> None:
        self._posteriors = posteriors
        self._default = default
        self._evidence = evidence

    def mastery(self, student_id: str, component: KnowledgeComponentId) -> MasteryEvidence:
        del student_id
        value = self._posteriors.get(component, self._default)
        return MasteryEvidence(posterior=Probability(value), evidence=self._evidence)
