"""Reporting how much a verdict is worth, without changing what the walk does.

Study 2 (ADR-0008) found the tracer's ceiling is the discriminative power of the fitted
parameters, not the traversal. These tests pin the reporting of that: the walk must behave
identically whether a component is flagged weak or not, and the flag must reach the trace.
"""

import pytest

from kda.domain import CERTAIN, KnowledgeComponentId, Probability
from kda.features.backward_tracing import (
    DEFAULT_WEAK_DISCRIMINABILITY,
    BackwardTracer,
    Evidence,
    MasteryEvidence,
    TraceResult,
)
from kda.features.knowledge_graph import PrerequisiteEdge, PrerequisiteGraph
from kda.features.mastery.posterior import BktParameters

THRESHOLD = Probability(0.95)


def kc(name: str) -> KnowledgeComponentId:
    return KnowledgeComponentId(name)


def parameters(guesses: float, slips: float) -> BktParameters:
    return BktParameters(
        prior=Probability(0.4),
        learns=Probability(0.1),
        guesses=Probability(guesses),
        slips=Probability(slips),
    )


class StubMastery:
    def __init__(self, posteriors: dict[str, float], discriminability: dict[str, float]) -> None:
        self._posteriors = posteriors
        self._discriminability = discriminability

    def mastery(self, student_id: str, component: KnowledgeComponentId) -> MasteryEvidence:
        del student_id
        return MasteryEvidence(
            posterior=Probability(self._posteriors.get(str(component), 0.99)),
            evidence=Evidence.FITTED,
            discriminability=Probability(self._discriminability.get(str(component), 1.0)),
        )


GRAPH = PrerequisiteGraph(
    components=[kc("a"), kc("b"), kc("c")],
    edges=[
        PrerequisiteEdge(prerequisite=kc("a"), dependent=kc("b")),
        PrerequisiteEdge(prerequisite=kc("b"), dependent=kc("c")),
    ],
)
POSTERIORS = {"a": 0.99, "b": 0.2, "c": 0.1}


def trace_with(discriminability: dict[str, float]) -> TraceResult:
    tracer = BackwardTracer(GRAPH, StubMastery(POSTERIORS, discriminability), THRESHOLD)
    return tracer.trace("s1", kc("c"))


def test_a_master_and_a_guesser_answering_alike_scores_zero_discriminability() -> None:
    """guess + slip = 1 is the degenerate boundary, and the two readings must agree."""
    degenerate = parameters(guesses=0.6, slips=0.4)

    assert degenerate.is_degenerate is True
    assert degenerate.discriminability.value == 0.0


def test_a_clean_fit_scores_the_gap_between_the_two_response_rates() -> None:
    assert parameters(guesses=0.1, slips=0.05).discriminability.value == pytest.approx(0.85)


def test_discriminability_never_goes_below_zero() -> None:
    assert parameters(guesses=0.9, slips=0.9).discriminability.value == 0.0


def test_a_weak_component_is_flagged_on_its_step() -> None:
    result = trace_with({"b": 0.3})

    assert [step.component for step in result.steps if step.weak] == [kc("b")]


def test_a_strong_component_is_not_flagged() -> None:
    assert trace_with({"b": 0.9}).weak_steps == ()


def test_a_component_exactly_on_the_bound_is_not_flagged() -> None:
    """Strictly below, so a fit sitting on the literature's edge is not called unusable."""
    assert trace_with({"b": DEFAULT_WEAK_DISCRIMINABILITY.value}).weak_steps == ()


def test_flagging_does_not_change_where_the_walk_halts() -> None:
    """The whole point of this design: the diagnosis is reported on, never altered."""
    weak = trace_with({"a": 0.1, "b": 0.1, "c": 0.1})
    strong = trace_with({})

    assert weak.gap == strong.gap
    assert [step.component for step in weak.steps] == [step.component for step in strong.steps]


def test_a_weak_gap_is_called_out_separately_from_a_weak_step() -> None:
    on_the_gap = trace_with({"b": 0.2})
    elsewhere = trace_with({"c": 0.2})

    assert on_the_gap.gap == kc("b")
    assert on_the_gap.gap_is_weak is True
    assert elsewhere.weak_steps != ()
    assert elsewhere.gap_is_weak is False


def test_the_explanation_warns_when_a_verdict_cannot_be_supported() -> None:
    rendered = trace_with({"b": 0.2}).explain()

    assert "caution" in rendered
    assert "the named gap is one of them" in rendered


def test_the_explanation_stays_quiet_when_every_verdict_holds() -> None:
    assert "caution" not in trace_with({}).explain()


def test_a_provider_with_no_parameters_behind_it_is_not_reported_as_weak() -> None:
    """A posterior supplied directly has no guess or slip to be weak about."""
    evidence = MasteryEvidence(posterior=Probability(0.5), evidence=Evidence.FITTED)

    assert evidence.discriminability == CERTAIN
