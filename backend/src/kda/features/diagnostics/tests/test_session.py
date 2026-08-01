import pytest

from kda.domain import KnowledgeComponentId, Probability
from kda.features.backward_tracing import BackwardTracer, Evidence
from kda.features.diagnostics import (
    ProbingMasteryProvider,
    ReplayProbeSource,
)
from kda.features.knowledge_graph import PrerequisiteEdge, PrerequisiteGraph
from kda.features.mastery.posterior import BktParameters
from kda.features.mastery.repository import FITTED, POOLED, StoredParameters

THRESHOLD = Probability(0.95)


def kc(name: str) -> KnowledgeComponentId:
    return KnowledgeComponentId(name)


def parameters(prior: float) -> BktParameters:
    return BktParameters(
        prior=Probability(prior),
        learns=Probability(0.15),
        guesses=Probability(0.15),
        slips=Probability(0.08),
    )


def stored(name: str, prior: float, source: str = FITTED) -> StoredParameters:
    return StoredParameters(
        component=kc(name),
        parameters=parameters(prior),
        source=source,
        students=100,
        opportunities=2000,
    )


def provider_for(
    responses: dict[tuple[str, KnowledgeComponentId], list[bool]],
    priors: dict[str, float],
    **kwargs: int,
) -> ProbingMasteryProvider:
    return ProbingMasteryProvider(
        stored={kc(n): stored(n, p) for n, p in priors.items()},
        pooled=parameters(0.4),
        probes=ReplayProbeSource(responses),  # type: ignore[arg-type]
        threshold=THRESHOLD,
        student_id="s1",
        **kwargs,
    )


def test_correct_answers_raise_the_posterior_above_the_prior() -> None:
    component = kc("a")
    provider = provider_for({("s1", component): [True] * 5}, {"a": 0.3})

    evidence = provider.mastery("s1", component)

    assert evidence.posterior.value > 0.3
    assert provider.record.probes_served > 0


def test_wrong_answers_lower_the_posterior() -> None:
    component = kc("a")
    provider = provider_for({("s1", component): [False] * 5}, {"a": 0.6})

    assert provider.mastery("s1", component).posterior.value < 0.6


def test_probing_stops_as_soon_as_the_threshold_is_cleared() -> None:
    """Asking again once the verdict is clear spends the learner's patience for nothing."""
    component = kc("a")
    provider = provider_for({("s1", component): [True] * 5}, {"a": 0.94}, per_component=5)

    provider.mastery("s1", component)

    assert provider.record.assessments[0].probes_served == 1


def test_a_component_with_no_probes_falls_back_to_its_prior() -> None:
    component = kc("a")
    provider = provider_for({}, {"a": 0.42})

    evidence = provider.mastery("s1", component)

    assert evidence.posterior.value == pytest.approx(0.42)
    assert provider.record.assessments[0].exhausted is True
    assert provider.record.probes_served == 0


def test_the_per_component_limit_is_respected() -> None:
    component = kc("a")
    provider = provider_for({("s1", component): [False] * 20}, {"a": 0.5}, per_component=3)

    provider.mastery("s1", component)

    assert provider.record.assessments[0].probes_served == 3


def test_the_session_budget_stops_further_probing() -> None:
    provider = provider_for(
        {("s1", kc("a")): [False] * 10, ("s1", kc("b")): [False] * 10},
        {"a": 0.5, "b": 0.5},
        budget=3,
        per_component=10,
    )

    provider.mastery("s1", kc("a"))
    provider.mastery("s1", kc("b"))

    assert provider.record.probes_served == 3
    assert provider.record.budget_exhausted is True


def test_pooled_parameters_are_reported_as_pooled() -> None:
    provider = ProbingMasteryProvider(
        stored={kc("a"): stored("a", 0.4, source=POOLED)},
        pooled=parameters(0.4),
        probes=ReplayProbeSource({}),
        threshold=THRESHOLD,
        student_id="s1",
    )
    assert provider.mastery("s1", kc("a")).evidence is Evidence.POOLED


def test_an_unknown_component_uses_the_pooled_set() -> None:
    provider = provider_for({}, {"a": 0.4})
    evidence = provider.mastery("s1", kc("never_seen"))
    assert evidence.evidence is Evidence.POOLED


def test_the_session_record_is_readable() -> None:
    component = kc("a")
    provider = provider_for({("s1", component): [True, True]}, {"a": 0.3})
    provider.mastery("s1", component)

    rendered = provider.record.render()

    assert "a" in rendered
    assert "probe" in rendered


def test_probing_changes_where_the_tracer_halts() -> None:
    """The point of the whole phase: evidence, not priors, decides the gap."""
    graph = PrerequisiteGraph(
        components=[kc("base"), kc("mid"), kc("top")],
        edges=[
            PrerequisiteEdge(prerequisite=kc("base"), dependent=kc("mid")),
            PrerequisiteEdge(prerequisite=kc("mid"), dependent=kc("top")),
        ],
    )
    priors = {"base": 0.5, "mid": 0.5, "top": 0.5}

    # Answering `base` correctly proves it mastered, so the walk stops at `mid` instead.
    answered = provider_for(
        {
            ("s1", kc("top")): [False] * 3,
            ("s1", kc("mid")): [False] * 3,
            ("s1", kc("base")): [True] * 5,
        },
        priors,
        budget=50,
    )
    with_evidence = BackwardTracer(graph, answered, THRESHOLD).trace("s1", kc("top"))

    # With no probes at all every component sits at its prior, so the walk runs to the root.
    unanswered = provider_for({}, priors, budget=50)
    without_evidence = BackwardTracer(graph, unanswered, THRESHOLD).trace("s1", kc("top"))

    assert with_evidence.gap == kc("mid")
    assert without_evidence.gap == kc("base")
