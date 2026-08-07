"""Who the system knows about, and the raw evidence a teacher has recorded for them.

Two things live here and they sit at different levels. A `Learner` is an enrolment record: a
code someone assigned, a year group, a class. A `RecordedAttempt` is one observed outcome —
this learner, this concept, right or wrong — and it is the input every later calculation is
built from. Posteriors, the backward walk, the Concept Bank and the journey are all derived;
attempts are the only thing a human supplies.

Nothing here identifies a person. The code is assigned by the teacher and means whatever their
own register means; the system never learns a name, a date of birth or a school. That is data
minimisation under Law No. 058/2021 taken as a design constraint rather than a policy written
afterwards, and it is why a learner's record can be shown on a projector during a defence.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from kda.domain import KnowledgeComponentId
from kda.features.learners.errors import (
    EmptyAttemptSequenceError,
    InvalidLearnerCodeError,
)

# Long enough for a school's own scheme, short enough to match the student_id columns the
# Concept Bank and the assessment log already use. A code that did not fit those would be
# accepted here and then truncated on the way to storage.
MAX_CODE_LENGTH = 64
MAX_CLASS_LABEL_LENGTH = 32
MAX_NOTE_LENGTH = 500


class YearGroup(Enum):
    """Rwandan lower secondary, which is the band the CBC sub-domain covers."""

    S1 = "S1"
    S2 = "S2"
    S3 = "S3"


@dataclass(frozen=True, slots=True)
class Learner:
    """One enrolled learner. No personal data by construction."""

    code: str
    year_group: YearGroup
    class_label: str
    note: str
    registered_at: datetime

    def render(self) -> str:
        where = f"{self.year_group.value}" + (f" {self.class_label}" if self.class_label else "")
        return f"{self.code} ({where})"


@dataclass(frozen=True, slots=True)
class RecordedAttempt:
    """One observed outcome at one concept.

    `ordinal` is the position of this attempt in that learner's sequence at that concept,
    counted from zero and continuing across sessions. It is not decoration: the diagnostic
    replays a learner's attempts in order and skips the ones earlier sessions already consumed,
    so an ordinal that restarted per session would feed the same evidence into the posterior
    twice. The arithmetic would stay correct while its inputs stopped being independent, which
    inflates confidence with nothing appearing to go wrong.
    """

    component: KnowledgeComponentId
    ordinal: int
    correct: bool
    session_id: str
    recorded_at: datetime


@dataclass(frozen=True, slots=True)
class RecordedMark:
    """A score as the teacher wrote it, kept alongside the outcomes derived from it."""

    component: KnowledgeComponentId
    score: int
    out_of: int
    session_id: str
    recorded_at: datetime

    @property
    def fraction(self) -> float:
        return self.score / self.out_of


@dataclass(frozen=True, slots=True)
class ConceptOutcomes:
    """What a teacher recorded at one concept in one sitting, in the order it happened."""

    component: KnowledgeComponentId
    outcomes: Sequence[bool]

    def __post_init__(self) -> None:
        if not self.outcomes:
            raise EmptyAttemptSequenceError(self.component)


def normalise_code(raw: str) -> str:
    """The one place a learner code is cleaned, so two spellings cannot become two learners.

    Surrounding whitespace is stripped and nothing else is changed. Case is preserved and
    significant: a school whose register distinguishes `1a` from `1A` is entitled to, and
    silently folding case here would merge two of their learners into one.
    """
    code = raw.strip()
    if not code:
        raise InvalidLearnerCodeError(raw, "a learner code cannot be blank")
    if len(code) > MAX_CODE_LENGTH:
        raise InvalidLearnerCodeError(
            raw, f"a learner code cannot exceed {MAX_CODE_LENGTH} characters"
        )
    if any(character.isspace() for character in code):
        raise InvalidLearnerCodeError(
            raw,
            "a learner code cannot contain spaces. It is used as an identifier in URLs and "
            "in the Concept Bank, where a stray space is invisible and produces a second "
            "learner nobody meant to create",
        )
    return code


def next_ordinals(already_recorded: int, outcomes: Sequence[bool]) -> tuple[tuple[int, bool], ...]:
    """Position each new outcome after the ones this learner already has at that concept."""
    return tuple((already_recorded + offset, correct) for offset, correct in enumerate(outcomes))
