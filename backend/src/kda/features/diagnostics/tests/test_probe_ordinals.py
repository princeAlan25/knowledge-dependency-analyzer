"""A returning learner must be asked something new, not re-shown answered attempts."""

from datetime import UTC, datetime

from kda.domain import KnowledgeComponentId, Probability
from kda.features.backward_tracing import Evidence
from kda.features.concept_bank import ConceptBankEntry, probes_already_served
from kda.features.diagnostics import ReplayProbeSource

COMPONENT = KnowledgeComponentId("a")
WHEN = datetime(2026, 8, 1, tzinfo=UTC)


def source(
    already: dict[tuple[str, KnowledgeComponentId], int] | None = None,
) -> ReplayProbeSource:
    return ReplayProbeSource(
        {("s1", COMPONENT): [True, False, True, False, True]}, already_served=already
    )


def test_a_first_session_starts_at_the_beginning() -> None:
    probes = source()
    first = probes.next_probe("s1", COMPONENT, 0)

    assert first is not None
    assert first.ordinal == 0
    assert probes.remaining("s1", COMPONENT) == 5


def test_a_returning_session_resumes_after_what_was_already_served() -> None:
    probes = source({("s1", COMPONENT): 3})

    first = probes.next_probe("s1", COMPONENT, 0)

    assert first is not None
    assert first.ordinal == 3
    assert probes.remaining("s1", COMPONENT) == 2


def test_the_resumed_response_is_the_right_one() -> None:
    """Ordinal 3 of [T,F,T,F,T] is False; replaying from zero would wrongly give True."""
    probes = source({("s1", COMPONENT): 3})
    probe = probes.next_probe("s1", COMPONENT, 0)

    assert probe is not None
    assert probes.respond("s1", probe).correct is False


def test_an_exhausted_learner_gets_no_further_probe() -> None:
    probes = source({("s1", COMPONENT): 5})
    assert probes.next_probe("s1", COMPONENT, 0) is None
    assert probes.remaining("s1", COMPONENT) == 0


def test_offsets_are_per_learner() -> None:
    probes = ReplayProbeSource(
        {("s1", COMPONENT): [True, True], ("s2", COMPONENT): [True, True]},
        already_served={("s1", COMPONENT): 2},
    )
    assert probes.next_probe("s1", COMPONENT, 0) is None
    assert probes.next_probe("s2", COMPONENT, 0) is not None


def test_the_offsets_come_straight_from_the_bank() -> None:
    banked = {
        COMPONENT: ConceptBankEntry(
            student_id="s1",
            component=COMPONENT,
            posterior=Probability(0.8),
            mastered=False,
            probes_served=3,
            evidence=Evidence.FITTED,
            confirmed_at=WHEN,
        )
    }
    assert probes_already_served(banked) == {("s1", COMPONENT): 3}


def test_no_bank_means_no_offset() -> None:
    assert probes_already_served({}) == {}
