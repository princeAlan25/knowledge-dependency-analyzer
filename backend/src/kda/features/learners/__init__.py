"""The learner register, and the evidence a teacher records against it.

This slice is where a real learner enters the system. Everything else computes: the tracer
walks, BKT updates, the Concept Bank remembers, the journey narrates. Only this holds what a
human actually typed in — who exists, and what they answered.

It stores no personal data. A learner is a code the teacher assigned, a year group and a class
label; the mapping from code to child stays in the teacher's own register. That is data
minimisation under Law No. 058/2021 built in rather than bolted on.
"""

from kda.features.learners.diagnosis import (
    ConceptEvidence,
    ConceptVerdict,
    DiagnosisOutcome,
    DiagnosisRunner,
    EvidenceReader,
)
from kda.features.learners.errors import (
    EmptyAttemptSequenceError,
    InvalidLearnerCodeError,
    LearnerCodeInUseError,
    LearnerRegistryError,
    NoRecordedEvidenceError,
    UnknownComponentError,
    UnknownLearnerError,
)
from kda.features.learners.learner import (
    ConceptOutcomes,
    Learner,
    RecordedAttempt,
    YearGroup,
    normalise_code,
)
from kda.features.learners.repository import LearnerRepository, SqlAlchemyLearnerRepository
from kda.features.learners.service import record_outcomes, register, require_learner

__all__ = [
    "ConceptEvidence",
    "ConceptOutcomes",
    "ConceptVerdict",
    "DiagnosisOutcome",
    "DiagnosisRunner",
    "EmptyAttemptSequenceError",
    "EvidenceReader",
    "InvalidLearnerCodeError",
    "Learner",
    "LearnerCodeInUseError",
    "LearnerRegistryError",
    "LearnerRepository",
    "NoRecordedEvidenceError",
    "RecordedAttempt",
    "SqlAlchemyLearnerRepository",
    "UnknownComponentError",
    "UnknownLearnerError",
    "YearGroup",
    "normalise_code",
    "record_outcomes",
    "register",
    "require_learner",
]
