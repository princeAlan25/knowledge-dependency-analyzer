from datetime import datetime

from pydantic import BaseModel, Field

from kda.features.learners.learner import (
    MAX_CLASS_LABEL_LENGTH,
    MAX_CODE_LENGTH,
    MAX_NOTE_LENGTH,
    Learner,
    RecordedAttempt,
    RecordedMark,
    YearGroup,
)
from kda.features.learners.marks import MAX_OUT_OF


class RegisterLearnerRequest(BaseModel):
    """What a teacher supplies to enrol someone.

    Every field here is either an identifier the teacher chose or a grouping label. There is
    deliberately no name, no date of birth, no school and no contact field: the system computes
    over none of them, and a field that exists will eventually be filled in.
    """

    code: str = Field(
        min_length=1,
        max_length=MAX_CODE_LENGTH,
        description="The identifier this learner is known by. No spaces.",
        examples=["RP-S1-001"],
    )
    year_group: YearGroup
    class_label: str = Field(default="", max_length=MAX_CLASS_LABEL_LENGTH, examples=["1A"])
    note: str = Field(
        default="",
        max_length=MAX_NOTE_LENGTH,
        description="Anything non-identifying worth keeping, e.g. 'joined mid-term'",
    )


class LearnerResponse(BaseModel):
    code: str
    year_group: str
    class_label: str
    note: str
    registered_at: datetime

    @classmethod
    def of(cls, learner: Learner) -> "LearnerResponse":
        return cls(
            code=learner.code,
            year_group=learner.year_group.value,
            class_label=learner.class_label,
            note=learner.note,
            registered_at=learner.registered_at,
        )


class LearnerListResponse(BaseModel):
    learners: list[LearnerResponse]


class ConceptOutcomesRequest(BaseModel):
    """One concept, and what the learner did at it, in the order it happened."""

    component_id: str = Field(min_length=1, max_length=128)
    outcomes: list[bool] = Field(
        min_length=1,
        description=(
            "True for a correct answer, false for an incorrect one, in the order the learner "
            "answered. Order matters: the estimate is updated one answer at a time."
        ),
    )


class RecordAttemptsRequest(BaseModel):
    concepts: list[ConceptOutcomesRequest] = Field(min_length=1)


class RecordedAttemptResponse(BaseModel):
    component_id: str
    ordinal: int
    correct: bool
    session_id: str
    recorded_at: datetime

    @classmethod
    def of(cls, attempt: RecordedAttempt) -> "RecordedAttemptResponse":
        return cls(
            component_id=str(attempt.component),
            ordinal=attempt.ordinal,
            correct=attempt.correct,
            session_id=attempt.session_id,
            recorded_at=attempt.recorded_at,
        )


class RecordAttemptsResponse(BaseModel):
    code: str
    session_id: str
    recorded: int
    correct: int
    attempts: list[RecordedAttemptResponse]


class MarkRequest(BaseModel):
    component_id: str = Field(min_length=1, max_length=128)
    score: int = Field(ge=0, description="How many they got right")
    out_of: int = Field(ge=1, le=MAX_OUT_OF, description="How many were asked")


class RecordMarksRequest(BaseModel):
    marks: list[MarkRequest] = Field(min_length=1)
    dry_run: bool = Field(
        default=False,
        description=(
            "Work out what each mark would imply and write nothing. Use this to show a teacher "
            "the range a mark could mean before they commit to it."
        ),
    )


class MarkBoundsResponse(BaseModel):
    """What a mark could mean, and what the system will take it to mean.

    A mark records how many answers were right, never the order. Bayesian Knowledge Tracing
    weighs later answers more heavily than earlier ones, so the same mark can imply very
    different estimates: on this system's real fitted parameters, 5 of 10 on one concept spans
    0.16 to 0.90 and 3 of 8 on another spans 0.12 to 0.94.

    These are two concrete orderings - every right answer first, and every right answer last -
    not proven bounds. Within the band real fits occupy they do bracket every interleaving, and
    a property test holds that; outside it they do not, and no claim is made. The disagreement
    between them is therefore a lower bound on the ambiguity, which is the safe direction: this
    may understate how little a mark settles and will not overstate it.
    """

    component_id: str
    score: int
    out_of: int
    lowest: float = Field(
        description=(
            "The lower of the two bunched orderings - all right answers first, and all last. "
            "Which of the two that is depends on the concept's parameters, so it is not stated."
        )
    )
    highest: float = Field(description="The higher of the same two orderings")
    assumed: float = Field(
        description="What the system will use: the right answers spread evenly through the set"
    )
    spread: float
    too_ambiguous: bool = Field(
        description=(
            "The order matters more than the mark does. Ask the teacher to enter the answers "
            "in order instead of accepting this reading."
        )
    )


class RecordMarksResponse(BaseModel):
    code: str
    session_id: str
    marks_recorded: int
    attempts_derived: int
    banked: bool = Field(description="False on a dry run, when nothing was written")
    bounds: list[MarkBoundsResponse]


class RecordedMarkResponse(BaseModel):
    component_id: str
    score: int
    out_of: int
    percentage: float
    session_id: str
    recorded_at: datetime

    @classmethod
    def of(cls, mark: RecordedMark) -> "RecordedMarkResponse":
        return cls(
            component_id=str(mark.component),
            score=mark.score,
            out_of=mark.out_of,
            percentage=mark.fraction * 100,
            session_id=mark.session_id,
            recorded_at=mark.recorded_at,
        )


class LearnerMarksResponse(BaseModel):
    code: str
    marks: list[RecordedMarkResponse]


class EvidenceSummaryResponse(BaseModel):
    """How much the system has to go on for this learner, per concept.

    `unseen` is what a diagnosis could still use. Attempts a previous session already consumed
    are not offered again, so a learner with plenty of recorded history can still have nothing
    left to answer with - and that is worth showing before someone runs a diagnosis and
    wonders why it halted early.
    """

    component_id: str
    recorded: int
    correct: int
    consumed: int
    unseen: int


class LearnerEvidenceResponse(BaseModel):
    code: str
    total_recorded: int
    total_unseen: int
    concepts: list[EvidenceSummaryResponse]


class DiagnoseRequest(BaseModel):
    failed_component_id: str = Field(min_length=1, max_length=128)
    budget: int = Field(
        default=30,
        ge=1,
        le=500,
        description="Maximum probes for the whole session, across every concept visited",
    )
    probes_per_component: int = Field(default=5, ge=1, le=50)
    dry_run: bool = Field(
        default=False,
        description=(
            "Run the diagnosis and return it without writing to the Concept Bank or the "
            "journey. Use for showing a result without changing what the next session sees."
        ),
    )


class ConceptVerdictResponse(BaseModel):
    component_id: str
    prior: float = Field(description="The estimate before this sitting's answers were applied")
    posterior: float = Field(description="The estimate after them")
    mastered: bool
    probes_served: int
    evidence: str
    discriminability: float
    weak: bool = Field(
        description="The parameters here can barely tell mastery from guessing; treat the "
        "verdict as a suggestion"
    )
    ran_out_of_evidence: bool = Field(
        description="No recorded attempts were left at this concept before the estimate "
        "settled. Not the same as failing it"
    )


class DiagnosisResponse(BaseModel):
    code: str
    failed_component_id: str
    halt_reason: str
    gap_component_id: str | None
    threshold: float
    visited: int
    probes_served: int
    budget_exhausted: bool
    weak_verdicts: int
    gap_is_weak: bool
    gap_rested_on_evidence: bool = Field(
        description=(
            "False when nothing has been recorded at the named gap, so its posterior is the "
            "population prior rather than a measurement of this learner. The walk is not "
            "wrong to stop there, but the answer is a starting guess, not a finding."
        )
    )
    unevidenced: list[str] = Field(
        description=(
            "Concepts the walk needed an answer at and had none recorded. Record something "
            "at these and run it again to get a diagnosis that rests on this learner."
        )
    )
    session_id: str
    banked: bool
    steps: list[ConceptVerdictResponse]
