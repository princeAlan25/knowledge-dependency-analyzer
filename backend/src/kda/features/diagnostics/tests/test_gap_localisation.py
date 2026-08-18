import pytest
from hypothesis import given
from hypothesis import strategies as st

from kda.domain import KnowledgeComponentId, Probability
from kda.features.backward_tracing import Evidence
from kda.features.diagnostics.gap_localisation import (
    LocalisationStudy,
    TrialOutcome,
    Verdict,
    choose_failed_components,
    classify,
    evidence_at,
    summarise,
    wilson_interval,
)
from kda.features.diagnostics.simulation import GraphView, SimulatedLearner, simulate_learner
from kda.features.diagnostics.strategies import BackwardWalk
from kda.features.knowledge_graph import PrerequisiteEdge, PrerequisiteGraph
from kda.features.mastery.posterior import BktParameters
from kda.features.mastery.repository import FITTED, POOLED, StoredParameters

THRESHOLD = Probability(0.95)


def kc(name: str) -> KnowledgeComponentId:
    return KnowledgeComponentId(name)


# base -> mid -> top, with `side` also feeding top.
COMPONENTS = [kc(n) for n in ("base", "mid", "side", "top")]
ANCESTORS = {
    kc("mid"): [kc("base")],
    kc("top"): [kc("base"), kc("mid"), kc("side")],
}
VIEW = GraphView(ANCESTORS, COMPONENTS)
GRAPH = PrerequisiteGraph(
    components=COMPONENTS,
    edges=[
        PrerequisiteEdge(prerequisite=kc("base"), dependent=kc("mid")),
        PrerequisiteEdge(prerequisite=kc("mid"), dependent=kc("top")),
        PrerequisiteEdge(prerequisite=kc("side"), dependent=kc("top")),
    ],
)

# Chosen so a master clears the threshold within a few probes and a non-master does not,
# which is what makes an exact localisation possible at all. Real fitted sets are noisier.
PARAMETERS = BktParameters(
    prior=Probability(0.4),
    learns=Probability(0.05),
    guesses=Probability(0.10),
    slips=Probability(0.05),
)
BY_COMPONENT = dict.fromkeys(COMPONENTS, PARAMETERS)


def stored(source: str = FITTED) -> dict[KnowledgeComponentId, StoredParameters]:
    return {
        component: StoredParameters(
            component=component,
            parameters=PARAMETERS,
            source=source,
            students=100,
            opportunities=2000,
        )
        for component in COMPONENTS
    }


def learner(gap: str = "mid", seed: int = 5) -> SimulatedLearner:
    return simulate_learner(
        student_id="sim1",
        true_gap=kc(gap),
        failed_component=kc("top"),
        graph=VIEW,
        parameters=BY_COMPONENT,
        seed=seed,
    )


def study(source: str = FITTED) -> LocalisationStudy:
    return LocalisationStudy(
        strategy=BackwardWalk(
            graph=GRAPH,
            stored=stored(source),
            pooled=PARAMETERS,
            threshold=THRESHOLD,
        ),
        view=VIEW,
        stored=stored(source),
    )


def outcome(verdict: Verdict, evidence: Evidence, probes: int = 4) -> TrialOutcome:
    return TrialOutcome(
        strategy="backward_tracer",
        student_id="sim1",
        failed_component=kc("top"),
        true_gap=kc("mid"),
        named_gap=kc("mid") if verdict is Verdict.EXACT else kc("base"),
        verdict=verdict,
        gap_evidence=evidence,
        probes_served=probes,
        components_visited=3,
        budget_exhausted=False,
    )


def test_a_generous_budget_localises_the_injected_gap_exactly() -> None:
    result = study().trial(learner(gap="mid"), budget=50)

    assert result.named_gap == kc("mid")
    assert result.verdict is Verdict.EXACT


def test_a_starving_budget_moves_the_answer_rather_than_blurring_it() -> None:
    """One probe is spent at the failed component; everything below it sits at its prior.

    Every unprobed component then reads as unmastered, so the walk runs past the real gap to
    the root. This is the effect the budget curve exists to expose.
    """
    result = study().trial(learner(gap="mid"), budget=1)

    assert result.budget_exhausted is True
    assert result.named_gap == kc("base")
    assert result.verdict is Verdict.EARLIER_THAN_GAP


def test_a_larger_budget_never_serves_fewer_probes() -> None:
    subject = learner(gap="mid")
    assert study().trial(subject, budget=50).probes_served >= (
        study().trial(subject, budget=3).probes_served
    )


def test_a_trial_is_reproducible_for_the_same_learner_and_budget() -> None:
    assert study().trial(learner(seed=9), budget=20) == study().trial(learner(seed=9), budget=20)


def test_running_a_budget_returns_one_outcome_per_learner() -> None:
    learners = [learner(seed=seed) for seed in (1, 2, 3)]
    assert len(study().run(learners, budget=20)) == 3


def test_naming_the_injected_gap_is_exact() -> None:
    assert classify(kc("mid"), kc("mid"), VIEW) is Verdict.EXACT


def test_naming_a_prerequisite_of_the_gap_is_earlier() -> None:
    assert classify(kc("base"), kc("mid"), VIEW) is Verdict.EARLIER_THAN_GAP


def test_naming_something_that_depends_on_the_gap_is_later() -> None:
    assert classify(kc("top"), kc("mid"), VIEW) is Verdict.LATER_THAN_GAP


def test_naming_an_unrelated_component_is_off_path() -> None:
    assert classify(kc("side"), kc("mid"), VIEW) is Verdict.OFF_PATH


def test_finding_no_gap_at_all_is_its_own_verdict() -> None:
    assert classify(None, kc("mid"), VIEW) is Verdict.NO_GAP_NAMED


def test_a_fitted_component_is_reported_as_fitted() -> None:
    assert evidence_at(kc("mid"), stored(FITTED)) is Evidence.FITTED


def test_a_pooled_component_is_reported_as_pooled() -> None:
    assert evidence_at(kc("mid"), stored(POOLED)) is Evidence.POOLED


def test_a_component_with_no_parameters_at_all_is_reported_as_pooled() -> None:
    assert evidence_at(kc("never_fitted"), stored(FITTED)) is Evidence.POOLED


def test_the_summary_separates_fitted_from_pooled_localisations() -> None:
    summary = summarise(
        20,
        [
            outcome(Verdict.EXACT, Evidence.FITTED),
            outcome(Verdict.EXACT, Evidence.FITTED),
            outcome(Verdict.EARLIER_THAN_GAP, Evidence.FITTED),
            outcome(Verdict.EXACT, Evidence.POOLED),
            outcome(Verdict.OFF_PATH, Evidence.POOLED),
        ],
    )

    assert summary.trials == 5
    assert summary.exact == 3
    assert (summary.fitted_trials, summary.fitted_exact) == (3, 2)
    assert (summary.pooled_trials, summary.pooled_exact) == (2, 1)


def test_the_summary_counts_every_verdict() -> None:
    summary = summarise(
        20,
        [
            outcome(Verdict.EXACT, Evidence.FITTED),
            outcome(Verdict.LATER_THAN_GAP, Evidence.FITTED),
        ],
    )

    assert summary.verdicts["exact"] == 1
    assert summary.verdicts["later_than_gap"] == 1
    assert summary.verdicts["no_gap_named"] == 0
    assert sum(summary.verdicts.values()) == summary.trials


def test_summarising_nothing_is_an_error_rather_than_a_zero() -> None:
    with pytest.raises(ValueError, match="nothing to summarise"):
        summarise(20, [])


def test_the_summary_reads_as_one_line_naming_both_strata() -> None:
    rendered = summarise(20, [outcome(Verdict.EXACT, Evidence.FITTED)]).render()

    assert "budget  20" in rendered
    assert "fitted" in rendered
    assert "pooled" in rendered


def test_the_interval_brackets_the_observed_rate() -> None:
    low, high = wilson_interval(50, 100)
    assert low < 0.5 < high


def test_the_interval_narrows_as_evidence_accumulates() -> None:
    narrow = wilson_interval(500, 1000)
    wide = wilson_interval(5, 10)
    assert (narrow[1] - narrow[0]) < (wide[1] - wide[0])


def test_an_interval_needs_at_least_one_trial() -> None:
    with pytest.raises(ValueError, match="at least one trial"):
        wilson_interval(0, 0)


@given(
    trials=st.integers(min_value=1, max_value=5000),
    fraction=st.floats(min_value=0.0, max_value=1.0),
)
def test_the_interval_stays_inside_zero_and_one(trials: int, fraction: float) -> None:
    """The reason for choosing Wilson over the normal approximation, stated as a property."""
    successes = round(fraction * trials)
    low, high = wilson_interval(successes, trials)

    assert 0.0 <= low <= high <= 1.0


def test_sampling_failed_components_is_reproducible() -> None:
    assert choose_failed_components(COMPONENTS, count=2, seed=4) == choose_failed_components(
        COMPONENTS, count=2, seed=4
    )


def test_sampling_never_asks_for_more_than_exists() -> None:
    assert len(choose_failed_components(COMPONENTS, count=99, seed=4)) == len(COMPONENTS)


def test_sampling_draws_without_replacement() -> None:
    drawn = choose_failed_components(COMPONENTS, count=4, seed=4)
    assert len(set(drawn)) == len(drawn)


def test_sampling_from_nothing_yields_nothing() -> None:
    assert choose_failed_components([], count=3, seed=4) == ()
