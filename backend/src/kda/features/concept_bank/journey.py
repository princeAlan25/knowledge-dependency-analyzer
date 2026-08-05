"""A learner's history, assembled from what was actually observed.

The Concept Bank answers "where does this learner stand". This answers "how did they get
there", which is the question a teacher asks and the one a bank of current values cannot
address, because each session overwrites the last.

The hierarchy is the dataset's own, not one invented for the screen: Junyi labels every
exercise with an area and a topic, so a journey groups **area -> topic -> component ->
observations in time order**. Nothing here manufactures a level. A component whose area or
topic is missing from the source data is reported under an explicit "unclassified" heading
rather than being hidden or given a plausible-looking parent.

What this deliberately does not contain: schools, classes, assignments, examinations. None of
those exist in the data, and inventing tables for records nobody will ever populate would put
empty structure on screen and imply the system tracks things it does not.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from kda.domain import KnowledgeComponentId, Probability
from kda.features.backward_tracing import Evidence
from kda.features.diagnostics import ComponentAssessment

UNCLASSIFIED = "unclassified"


@dataclass(frozen=True, slots=True)
class Assessment:
    """One observation of one learner at one component."""

    component: KnowledgeComponentId
    prior: Probability
    posterior: Probability
    mastered: bool
    probes_served: int
    evidence: Evidence
    session_id: str
    observed_at: datetime

    @property
    def movement(self) -> float:
        """How far the estimate moved. Negative means the evidence argued against mastery."""
        return self.posterior.value - self.prior.value

    def render(self) -> str:
        return (
            f"{self.component} {self.prior} -> {self.posterior} "
            f"after {self.probes_served} probe(s) [{self.evidence.value}]"
        )


def observations_from_session(
    assessments: Iterable[ComponentAssessment],
    threshold: Probability,
    now: datetime | None = None,
) -> tuple[Assessment, ...]:
    """Turn one session's assessments into observations for the history.

    Only components that were actually probed, matching what the bank stores. An assessment
    that served no probes carries no evidence about this learner, and recording it would put a
    flat line in their history for a question nobody asked.
    """
    observed_at = now or datetime.now(UTC)
    return tuple(
        Assessment(
            component=assessment.component,
            prior=assessment.prior,
            posterior=assessment.posterior,
            mastered=assessment.posterior.exceeds(threshold),
            probes_served=assessment.probes_served,
            evidence=assessment.evidence,
            session_id="",
            observed_at=observed_at,
        )
        for assessment in assessments
        if assessment.probes_served > 0
    )


@dataclass(frozen=True, slots=True)
class ComponentHistory:
    """Everything ever observed at one component, oldest first."""

    component: KnowledgeComponentId
    assessments: tuple[Assessment, ...]

    @property
    def latest(self) -> Assessment:
        return self.assessments[-1]

    @property
    def first_seen(self) -> datetime:
        return self.assessments[0].observed_at

    @property
    def total_probes(self) -> int:
        return sum(a.probes_served for a in self.assessments)

    @property
    def mastered(self) -> bool:
        return self.latest.mastered

    @property
    def sessions(self) -> int:
        return len({a.session_id for a in self.assessments})


@dataclass(frozen=True, slots=True)
class TopicHistory:
    topic: str
    components: tuple[ComponentHistory, ...]

    @property
    def mastered(self) -> int:
        return sum(1 for c in self.components if c.mastered)

    @property
    def assessed(self) -> int:
        return len(self.components)


@dataclass(frozen=True, slots=True)
class AreaHistory:
    area: str
    topics: tuple[TopicHistory, ...]

    @property
    def mastered(self) -> int:
        return sum(t.mastered for t in self.topics)

    @property
    def assessed(self) -> int:
        return sum(t.assessed for t in self.topics)


@dataclass(frozen=True, slots=True)
class SessionSummary:
    """One sitting, as a teacher would recognise it."""

    session_id: str
    started_at: datetime
    components: int
    probes_served: int
    mastered: int

    def render(self) -> str:
        return (
            f"{self.started_at:%Y-%m-%d %H:%M} - {self.components} component(s), "
            f"{self.probes_served} probe(s), {self.mastered} mastered"
        )


@dataclass(frozen=True, slots=True)
class LearnerJourney:
    student_id: str
    areas: tuple[AreaHistory, ...]
    sessions: tuple[SessionSummary, ...]

    @property
    def components_assessed(self) -> int:
        return sum(a.assessed for a in self.areas)

    @property
    def components_mastered(self) -> int:
        return sum(a.mastered for a in self.areas)

    @property
    def total_probes(self) -> int:
        return sum(s.probes_served for s in self.sessions)

    @property
    def first_seen(self) -> datetime | None:
        return self.sessions[0].started_at if self.sessions else None

    @property
    def last_seen(self) -> datetime | None:
        return self.sessions[-1].started_at if self.sessions else None

    def render(self) -> str:
        if not self.sessions:
            return f"{self.student_id}: never assessed"
        return (
            f"{self.student_id}: {self.components_mastered}/{self.components_assessed} "
            f"mastered over {len(self.sessions)} session(s), {self.total_probes} probe(s)"
        )


@dataclass(frozen=True, slots=True)
class LearnerSummary:
    """Enough to recognise a learner in a list and choose between them.

    Exists because the screens previously required knowing an identifier before anything
    happened, which is only usable by someone who already knows the answer.
    """

    student_id: str
    components_assessed: int
    components_mastered: int
    sessions: int
    last_seen: datetime | None

    def render(self) -> str:
        return (
            f"{self.student_id}: {self.components_mastered}/{self.components_assessed} "
            f"mastered over {self.sessions} session(s)"
        )


@dataclass(frozen=True, slots=True)
class ComponentPlacement:
    """Where a component sits in the dataset's own classification."""

    area: str
    topic: str


def build_journey(
    student_id: str,
    assessments: Iterable[Assessment],
    placement: Mapping[KnowledgeComponentId, ComponentPlacement],
) -> LearnerJourney:
    """Group observations into area -> topic -> component, and into sessions.

    Ordering is by observation time throughout, and ties break on the identifier, so two
    renders of one history are identical. A teacher comparing a printout with the screen
    should not have to wonder whether the order means anything.
    """
    ordered = sorted(assessments, key=lambda a: (a.observed_at, a.component))

    by_component: dict[KnowledgeComponentId, list[Assessment]] = {}
    for assessment in ordered:
        by_component.setdefault(assessment.component, []).append(assessment)

    by_area: dict[str, dict[str, list[ComponentHistory]]] = {}
    for component, records in by_component.items():
        where = placement.get(component, ComponentPlacement(UNCLASSIFIED, UNCLASSIFIED))
        history = ComponentHistory(component=component, assessments=tuple(records))
        by_area.setdefault(where.area, {}).setdefault(where.topic, []).append(history)

    areas = tuple(
        AreaHistory(
            area=area,
            topics=tuple(
                TopicHistory(
                    topic=topic,
                    components=tuple(sorted(histories, key=lambda h: h.component)),
                )
                for topic, histories in sorted(topics.items())
            ),
        )
        for area, topics in sorted(by_area.items())
    )

    return LearnerJourney(
        student_id=student_id,
        areas=areas,
        sessions=_summarise_sessions(ordered),
    )


def _summarise_sessions(ordered: Sequence[Assessment]) -> tuple[SessionSummary, ...]:
    grouped: dict[str, list[Assessment]] = {}
    for assessment in ordered:
        grouped.setdefault(assessment.session_id, []).append(assessment)

    summaries = [
        SessionSummary(
            session_id=session_id,
            started_at=min(a.observed_at for a in records),
            components=len({a.component for a in records}),
            probes_served=sum(a.probes_served for a in records),
            mastered=sum(1 for a in records if a.mastered),
        )
        for session_id, records in grouped.items()
    ]
    return tuple(sorted(summaries, key=lambda s: (s.started_at, s.session_id)))
