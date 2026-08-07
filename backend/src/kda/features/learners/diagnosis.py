"""The result of diagnosing a registered learner from the evidence recorded about them.

A diagnosis needs the graph, the fitted parameters and the Concept Bank, and this slice may
reach none of them. So it declares the shape of the answer and the Protocol that produces one,
and the composition root supplies an implementation built from the slices that do own those
things.

The types below hold primitives only. That is not laziness: it is what lets this slice state
what it needs without importing another slice's vocabulary, and it keeps the boundary the
architecture claims to have.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class ConceptVerdict:
    """One concept the walk visited, and what the recorded evidence said about it."""

    component: str
    prior: float
    posterior: float
    mastered: bool
    probes_served: int
    evidence: str
    discriminability: float
    weak: bool
    # True when the learner ran out of recorded attempts at this concept before the estimate
    # settled. Distinct from a low posterior: one means "they do not know it", the other means
    # "nobody has recorded enough for us to say", and a teacher must be able to tell them
    # apart before acting.
    ran_out_of_evidence: bool


@dataclass(frozen=True, slots=True)
class DiagnosisOutcome:
    code: str
    failed_component: str
    halt_reason: str
    gap_component: str | None
    threshold: float
    visited: int
    probes_served: int
    budget_exhausted: bool
    weak_verdicts: int
    gap_is_weak: bool
    session_id: str
    # False when the caller asked for a dry run, so a result shown on screen can be told apart
    # from one that changed what the next session will see.
    banked: bool
    steps: tuple[ConceptVerdict, ...]

    @property
    def gap_rested_on_evidence(self) -> bool:
        """Whether the named gap was actually observed, or only assumed.

        The walk halts on the first concept below threshold whose own prerequisites are all
        above it. When nothing has been recorded at that concept, its posterior is the
        population prior and the halt says nothing about this learner - the number on screen is
        what an average learner would score, presented in a report about a named child.

        The tracer is not wrong to stop there; with no evidence it has nothing better to go on.
        But a teacher reading "teach this next" is entitled to know which of the two answers
        they are looking at, so this is reported rather than left to be inferred from a
        probe count of zero.
        """
        if self.gap_component is None:
            return False
        return any(
            step.component == self.gap_component and step.probes_served > 0 for step in self.steps
        )

    @property
    def unevidenced(self) -> tuple[str, ...]:
        """Concepts the walk needed an answer at and had none recorded.

        This is the actionable half of a thin diagnosis: record something at these and run it
        again. Without it a teacher is told the result is weak and given nothing to do about
        it.
        """
        return tuple(step.component for step in self.steps if step.ran_out_of_evidence)


class DiagnosisRunner(Protocol):
    def __call__(
        self,
        *,
        code: str,
        failed_component: str,
        budget: int,
        probes_per_component: int,
        dry_run: bool,
    ) -> DiagnosisOutcome: ...


@dataclass(frozen=True, slots=True)
class ConceptEvidence:
    """How much recorded evidence exists at one concept, and how much is still usable."""

    component: str
    recorded: int
    correct: int
    consumed: int

    @property
    def unseen(self) -> int:
        return max(0, self.recorded - self.consumed)


class EvidenceReader(Protocol):
    """Reads what has been recorded, and how much of it earlier sessions already used.

    The consumed count comes from the Concept Bank, which this slice cannot read, so this is
    injected for the same reason the runner is.
    """

    def __call__(self, code: str) -> Sequence[ConceptEvidence]: ...
