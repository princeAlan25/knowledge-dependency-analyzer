from collections.abc import Mapping, Sequence
from datetime import datetime

from pydantic import BaseModel, Field

from kda.domain import KnowledgeComponentId
from kda.features.concept_bank.bank import ConceptBankEntry
from kda.features.concept_bank.journey import LearnerJourney, LearnerSummary


class MasteryStateResponse(BaseModel):
    component_id: str
    posterior: float
    mastered: bool
    probes_served: int = Field(
        description="Opportunities consumed across every session, not just the most recent"
    )
    evidence: str
    confirmed_at: datetime


class LearnerSummaryResponse(BaseModel):
    student_id: str
    components_assessed: int
    components_mastered: int
    sessions: int
    last_seen: datetime | None


class LearnerListResponse(BaseModel):
    """Everyone the system holds anything on, so a user can choose rather than recall.

    Includes learners with bank entries but no session history, because they are people the
    system knows about and omitting them would make the list quietly wrong.
    """

    learners: list[LearnerSummaryResponse]

    @classmethod
    def of(cls, summaries: Sequence[LearnerSummary]) -> "LearnerListResponse":
        return cls(
            learners=[
                LearnerSummaryResponse(
                    student_id=summary.student_id,
                    components_assessed=summary.components_assessed,
                    components_mastered=summary.components_mastered,
                    sessions=summary.sessions,
                    last_seen=summary.last_seen,
                )
                for summary in summaries
            ]
        )


class AssessmentResponse(BaseModel):
    prior: float
    posterior: float
    mastered: bool
    probes_served: int
    evidence: str
    session_id: str
    observed_at: datetime


class ComponentHistoryResponse(BaseModel):
    component_id: str
    mastered: bool
    sessions: int
    total_probes: int
    first_seen: datetime
    assessments: list[AssessmentResponse]


class TopicHistoryResponse(BaseModel):
    topic: str
    assessed: int
    mastered: int
    components: list[ComponentHistoryResponse]


class AreaHistoryResponse(BaseModel):
    area: str
    assessed: int
    mastered: int
    topics: list[TopicHistoryResponse]


class SessionSummaryResponse(BaseModel):
    session_id: str
    started_at: datetime
    components: int
    probes_served: int
    mastered: int


class LearnerJourneyResponse(BaseModel):
    """One learner's history, grouped the way the dataset classifies its own components.

    Empty rather than absent for a learner nobody has assessed: not knowing anything about
    someone is an ordinary state on a first visit, and the screen renders it as "no history
    yet" rather than as an error.

    History exists only from the point the assessment log shipped. A learner assessed before
    that has bank entries and no observations behind them, and the client is told the count so
    it can say so rather than implying the learner did nothing.
    """

    student_id: str
    components_assessed: int
    components_mastered: int
    total_probes: int
    first_seen: datetime | None
    last_seen: datetime | None
    banked_components: int = Field(
        description="Entries in the concept bank, which may exceed the components with "
        "recorded history if the learner was assessed before history was kept"
    )
    areas: list[AreaHistoryResponse]
    sessions: list[SessionSummaryResponse]

    @classmethod
    def of(cls, journey: LearnerJourney, banked_components: int) -> "LearnerJourneyResponse":
        return cls(
            student_id=journey.student_id,
            components_assessed=journey.components_assessed,
            components_mastered=journey.components_mastered,
            total_probes=journey.total_probes,
            first_seen=journey.first_seen,
            last_seen=journey.last_seen,
            banked_components=banked_components,
            areas=[
                AreaHistoryResponse(
                    area=area.area,
                    assessed=area.assessed,
                    mastered=area.mastered,
                    topics=[
                        TopicHistoryResponse(
                            topic=topic.topic,
                            assessed=topic.assessed,
                            mastered=topic.mastered,
                            components=[
                                ComponentHistoryResponse(
                                    component_id=history.component,
                                    mastered=history.mastered,
                                    sessions=history.sessions,
                                    total_probes=history.total_probes,
                                    first_seen=history.first_seen,
                                    assessments=[
                                        AssessmentResponse(
                                            prior=a.prior.value,
                                            posterior=a.posterior.value,
                                            mastered=a.mastered,
                                            probes_served=a.probes_served,
                                            evidence=a.evidence.value,
                                            session_id=a.session_id,
                                            observed_at=a.observed_at,
                                        )
                                        for a in history.assessments
                                    ],
                                )
                                for history in topic.components
                            ],
                        )
                        for topic in area.topics
                    ],
                )
                for area in journey.areas
            ],
            sessions=[
                SessionSummaryResponse(
                    session_id=summary.session_id,
                    started_at=summary.started_at,
                    components=summary.components,
                    probes_served=summary.probes_served,
                    mastered=summary.mastered,
                )
                for summary in journey.sessions
            ],
        )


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
