"""Marks, and the honest problem with turning one into a mastery estimate.

A teacher works in marks. "Eight out of ten on adding fractions" is how a score book reads,
and demanding ten separate right/wrong taps for something already written down is how a system
gets abandoned. So marks go in.

But a mark is not what Bayesian Knowledge Tracing consumes. BKT reads one answer at a time and
applies a learning transition after each, which means **later answers weigh more than earlier
ones**. A mark records how many were right, never the order, and the order turns out to matter
enormously.

Measured on this system's own mean fitted parameters (guess 0.308, slip 0.136), over every
ordering:

    7 of 10   posterior 0.935 to 0.998   (spread 0.06)
    6 of 8    posterior 0.955 to 0.995   (spread 0.04)
    2 of 5    posterior 0.159 to 0.651   (spread 0.49)
    3 of 8    posterior 0.130 to 0.854   (spread 0.72)
    5 of 10   posterior 0.175 to 0.983   (spread 0.81)

A middling mark pins down almost nothing. Five out of ten is consistent with a learner who has
clearly not got it and with one who clearly has, depending only on whether the right answers
came first or last. A high mark is safe because it reaches the ceiling either way.

This module therefore does three things rather than one. It expands a mark into the binary
outcomes BKT needs; it records that the order was **not** observed, so nothing downstream can
mistake a derived sequence for a witnessed one; and it reports the bounds, so the screen can
tell a teacher when a mark is too ambiguous to act on and ask for the order instead.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from kda.domain import KnowledgeComponentId
from kda.features.learners.errors import InvalidMarkError

# Beyond this the expansion writes a great many attempts for one entry, and a teacher almost
# certainly means something other than "this learner answered 200 questions on one concept".
MAX_OUT_OF = 100


@dataclass(frozen=True, slots=True)
class Mark:
    """A score out of a total, at one concept."""

    component: KnowledgeComponentId
    score: int
    out_of: int

    def __post_init__(self) -> None:
        if self.out_of < 1 or self.out_of > MAX_OUT_OF:
            raise InvalidMarkError(
                self.component, f"the total must be between 1 and {MAX_OUT_OF}, not {self.out_of}"
            )
        if self.score < 0 or self.score > self.out_of:
            raise InvalidMarkError(
                self.component,
                f"a score of {self.score} is impossible out of {self.out_of}",
            )

    @property
    def fraction(self) -> float:
        return self.score / self.out_of


def expand(mark: Mark) -> tuple[bool, ...]:
    """Turn a mark into the binary sequence BKT reads, spreading the right answers evenly.

    Even spreading rather than all-right-then-wrong or the reverse, because those two are the
    extremes: they produce the lowest and the highest posterior a mark can imply, and choosing
    either would silently commit the system to the most pessimistic or most optimistic reading
    of a score the teacher did not order. Interleaving assumes neither decline nor improvement,
    which is the only assumption the data supports.

    It is still an assumption. The sequence is recorded as order-unobserved for that reason,
    and `bounds_of` exists so the range is reportable rather than implied.
    """
    step = mark.score / mark.out_of
    carried = 0.0
    sequence: list[bool] = []
    for _ in range(mark.out_of):
        carried += step
        if carried >= 1.0 - 1e-9:
            sequence.append(True)
            carried -= 1.0
        else:
            sequence.append(False)
    return tuple(sequence)


def extremes(mark: Mark) -> tuple[tuple[bool, ...], tuple[bool, ...]]:
    """The two bunched orderings, which between them bracket every other ordering.

    Right answers first and right answers last. Every interleaving of the same mark falls
    between what these two produce, so the range costs two traces rather than one per
    permutation - which is what lets it be shown while a teacher is still typing.

    **Which of the two is the lower is deliberately not stated here.** Ordinarily it is
    correct-first, because BKT applies its learning transition after every observation and so
    weighs later evidence more heavily. But when guess and slip are both zero every answer
    becomes conclusive and an observation that contradicts the current belief is impossible
    under the model, which freezes the posterior instead of moving it - and the order reverses.
    A property test found that case; an earlier version of this module asserted the ordering
    and would have labelled such a concept's bounds backwards. The caller takes the minimum and
    maximum of the two rather than trusting a rule with an exception in it.
    """
    rights = (True,) * mark.score
    wrongs = (False,) * (mark.out_of - mark.score)
    return rights + wrongs, wrongs + rights


@dataclass(frozen=True, slots=True)
class MarkBounds:
    """What a mark could mean, and what this system will take it to mean."""

    component: str
    score: int
    out_of: int
    lowest: float
    highest: float
    assumed: float

    @property
    def spread(self) -> float:
        return self.highest - self.lowest

    @property
    def too_ambiguous(self) -> bool:
        """Whether the order matters more than the mark does.

        A third of the scale is the line. Below it the reading is robust to how the answers
        fell; above it the mark is consistent with two opposite conclusions and a teacher
        should be asked for the order rather than handed a number.
        """
        return self.spread > 0.33


class MarkBoundsReader(Protocol):
    """Computes the range a mark could imply, from the fitted parameters of its concept.

    Injected, like the diagnosis runner: the parameters live in the mastery slice and this one
    may not reach it.
    """

    def __call__(self, code: str, marks: Sequence[Mark]) -> Sequence[MarkBounds]: ...
