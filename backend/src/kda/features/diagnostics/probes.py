"""Probe selection and the evidence a probe yields.

A probe is one opportunity at one knowledge component. The Junyi release ships attempt logs
but no item bank — no question text, no answer keys — so a probe here replays a real held-out
attempt rather than inventing one. Every response fed into a posterior is therefore an outcome
a real learner actually produced, which is what keeps the gap-localisation study in Phase 9
reproducible from the dataset alone. Authored items for the Rwandan CBC sub-domain arrive in
Phase 8 and plug in behind the same protocol.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from kda.domain import KnowledgeComponentId


@dataclass(frozen=True, slots=True)
class Probe:
    """One opportunity to observe a learner at a component."""

    component: KnowledgeComponentId
    # Which of that learner's attempts this replays, so a session is reproducible and a
    # served probe can be traced back to the row it came from.
    ordinal: int

    def render(self) -> str:
        return f"probe {self.ordinal} at {self.component}"


@dataclass(frozen=True, slots=True)
class ProbeResponse:
    probe: Probe
    correct: bool


class ProbeSource(Protocol):
    """Supplies probes for a learner at a component, and the outcome of answering one.

    Splitting selection from outcome keeps the tracer honest: it asks for a probe, then asks
    what happened, and never sees the response before deciding to ask.
    """

    def next_probe(
        self, student_id: str, component: KnowledgeComponentId, served: int
    ) -> Probe | None: ...

    def respond(self, student_id: str, probe: Probe) -> ProbeResponse: ...


class ReplayProbeSource:
    """Serves a learner's real attempts at a component, in recorded order.

    `responses` holds each learner's ordered outcomes per component, as taken from the log.
    Serving them in order reproduces what that learner actually did, one opportunity at a
    time, which is exactly the evidence BKT's filter expects.

    `already_served` records how many of those opportunities earlier sessions consumed.
    Without it a returning learner is shown the same attempts again and their evidence is
    counted twice: the posterior stays arithmetically correct while its inputs stop being
    independent, which inflates confidence without anything appearing to go wrong. The counts
    come from the Concept Bank, which already records `probes_served` per component.
    """

    def __init__(
        self,
        responses: Mapping[tuple[str, KnowledgeComponentId], Sequence[bool]],
        already_served: Mapping[tuple[str, KnowledgeComponentId], int] | None = None,
    ) -> None:
        self._responses = responses
        self._already_served = dict(already_served or {})

    def next_probe(
        self, student_id: str, component: KnowledgeComponentId, served: int
    ) -> Probe | None:
        ordinal = self._offset(student_id, component) + served
        available = self._responses.get((student_id, component), ())
        if ordinal >= len(available):
            return None
        return Probe(component=component, ordinal=ordinal)

    def respond(self, student_id: str, probe: Probe) -> ProbeResponse:
        available = self._responses.get((student_id, probe.component), ())
        return ProbeResponse(probe=probe, correct=bool(available[probe.ordinal]))

    def remaining(self, student_id: str, component: KnowledgeComponentId) -> int:
        """Opportunities this learner has not yet been shown."""
        total = len(self._responses.get((student_id, component), ()))
        return max(0, total - self._offset(student_id, component))

    def _offset(self, student_id: str, component: KnowledgeComponentId) -> int:
        return self._already_served.get((student_id, component), 0)
