from collections.abc import Mapping
from datetime import datetime

from pydantic import BaseModel, Field

from kda.domain import KnowledgeComponentId
from kda.features.concept_bank.bank import ConceptBankEntry


class MasteryStateResponse(BaseModel):
    component_id: str
    posterior: float
    mastered: bool
    probes_served: int = Field(
        description="Opportunities consumed across every session, not just the most recent"
    )
    evidence: str
    confirmed_at: datetime


class StudentMasteryResponse(BaseModel):
    """What this learner has been assessed on, and nothing else.

    Components absent from `assessed` carry no learner-specific evidence at all. They are
    omitted rather than returned at their population prior, because a client that received a
    number for every component could not tell the two apart, and a dashboard colouring the
    whole graph from population averages would be showing the average learner's knowledge as
    though it were this one's. Whoever renders this has to decide what to do about the
    unassessed, which is the correct place for that decision.
    """

    student_id: str
    assessed: list[MasteryStateResponse]

    @classmethod
    def of(
        cls,
        student_id: str,
        banked: Mapping[KnowledgeComponentId, ConceptBankEntry],
    ) -> "StudentMasteryResponse":
        return cls(
            student_id=student_id,
            assessed=[
                MasteryStateResponse(
                    component_id=component,
                    posterior=entry.posterior.value,
                    mastered=entry.mastered,
                    probes_served=entry.probes_served,
                    evidence=entry.evidence.value,
                    confirmed_at=entry.confirmed_at,
                )
                for component, entry in sorted(banked.items())
            ],
        )
