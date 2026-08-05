from datetime import UTC, datetime, timedelta

from kda.domain import KnowledgeComponentId, Probability
from kda.features.backward_tracing import Evidence
from kda.features.concept_bank.journey import (
    UNCLASSIFIED,
    Assessment,
    ComponentPlacement,
    build_journey,
)

START = datetime(2026, 8, 1, 9, 0, tzinfo=UTC)


def kc(name: str) -> KnowledgeComponentId:
    return KnowledgeComponentId(name)


def seen(
    component: str,
    minutes: int,
    session: str,
    prior: float = 0.4,
    posterior: float = 0.9,
    probes: int = 3,
    mastered: bool | None = None,
) -> Assessment:
    return Assessment(
        component=kc(component),
        prior=Probability(prior),
        posterior=Probability(posterior),
        mastered=posterior >= 0.95 if mastered is None else mastered,
        probes_served=probes,
        evidence=Evidence.FITTED,
        session_id=session,
        observed_at=START + timedelta(minutes=minutes),
    )


PLACEMENT = {
    kc("addition_1"): ComponentPlacement("math", "arithmetic"),
    kc("addition_2"): ComponentPlacement("math", "arithmetic"),
    kc("angles_1"): ComponentPlacement("math", "geometry"),
}


class TestHierarchy:
    def test_components_group_under_their_topic_and_area(self) -> None:
        journey = build_journey(
            "s1",
            [seen("addition_1", 0, "a"), seen("angles_1", 5, "a")],
            PLACEMENT,
        )

        assert [area.area for area in journey.areas] == ["math"]
        assert [topic.topic for topic in journey.areas[0].topics] == ["arithmetic", "geometry"]

    def test_a_component_the_dataset_never_classified_says_so(self) -> None:
        """Better an explicit heading than a plausible-looking parent nobody chose."""
        journey = build_journey("s1", [seen("mystery", 0, "a")], PLACEMENT)

        assert journey.areas[0].area == UNCLASSIFIED
        assert journey.areas[0].topics[0].topic == UNCLASSIFIED

    def test_counts_roll_up_through_the_hierarchy(self) -> None:
        journey = build_journey(
            "s1",
            [
                seen("addition_1", 0, "a", posterior=0.99),
                seen("addition_2", 1, "a", posterior=0.2),
                seen("angles_1", 2, "a", posterior=0.98),
            ],
            PLACEMENT,
        )

        assert journey.components_assessed == 3
        assert journey.components_mastered == 2
        assert journey.areas[0].assessed == 3
        assert journey.areas[0].mastered == 2


class TestComponentHistory:
    def test_repeated_visits_are_kept_in_the_order_they_happened(self) -> None:
        journey = build_journey(
            "s1",
            [
                seen("addition_1", 30, "b", prior=0.7, posterior=0.97),
                seen("addition_1", 0, "a", prior=0.4, posterior=0.7),
            ],
            PLACEMENT,
        )
        history = journey.areas[0].topics[0].components[0]

        assert len(history.assessments) == 2
        assert history.assessments[0].posterior.value == 0.7
        assert history.latest.posterior.value == 0.97

    def test_the_latest_visit_decides_whether_it_is_mastered(self) -> None:
        journey = build_journey(
            "s1",
            [
                seen("addition_1", 0, "a", posterior=0.99),
                seen("addition_1", 30, "b", posterior=0.30),
            ],
            PLACEMENT,
        )

        assert journey.areas[0].topics[0].components[0].mastered is False

    def test_probes_accumulate_across_visits(self) -> None:
        journey = build_journey(
            "s1",
            [seen("addition_1", 0, "a", probes=3), seen("addition_1", 30, "b", probes=4)],
            PLACEMENT,
        )

        assert journey.areas[0].topics[0].components[0].total_probes == 7

    def test_movement_shows_which_way_the_evidence_argued(self) -> None:
        journey = build_journey(
            "s1", [seen("addition_1", 0, "a", prior=0.8, posterior=0.3)], PLACEMENT
        )
        assessment = journey.areas[0].topics[0].components[0].latest

        assert assessment.movement < 0

    def test_a_component_visited_twice_in_one_session_counts_one_session(self) -> None:
        journey = build_journey(
            "s1",
            [seen("addition_1", 0, "a"), seen("addition_1", 2, "a")],
            PLACEMENT,
        )

        assert journey.areas[0].topics[0].components[0].sessions == 1


class TestSessions:
    def test_sessions_are_summarised_oldest_first(self) -> None:
        journey = build_journey(
            "s1",
            [
                seen("addition_1", 60, "second"),
                seen("addition_1", 0, "first"),
                seen("angles_1", 1, "first"),
            ],
            PLACEMENT,
        )

        assert [s.session_id for s in journey.sessions] == ["first", "second"]
        assert journey.sessions[0].components == 2

    def test_totals_come_from_the_sessions(self) -> None:
        journey = build_journey(
            "s1",
            [seen("addition_1", 0, "a", probes=3), seen("angles_1", 60, "b", probes=5)],
            PLACEMENT,
        )

        assert journey.total_probes == 8
        assert journey.first_seen == START
        assert journey.last_seen == START + timedelta(minutes=60)

    def test_a_learner_never_assessed_is_empty_rather_than_an_error(self) -> None:
        journey = build_journey("nobody", [], PLACEMENT)

        assert journey.areas == ()
        assert journey.sessions == ()
        assert journey.first_seen is None
        assert "never assessed" in journey.render()

    def test_two_renders_of_one_history_are_identical(self) -> None:
        records = [seen("addition_2", 5, "a"), seen("addition_1", 5, "a"), seen("angles_1", 0, "a")]

        first = build_journey("s1", records, PLACEMENT)
        second = build_journey("s1", list(reversed(records)), PLACEMENT)

        assert first == second
