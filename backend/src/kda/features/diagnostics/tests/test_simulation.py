from kda.domain import KnowledgeComponentId, Probability
from kda.features.diagnostics.simulation import (
    GraphView,
    SimulatedLearner,
    choose_injected_gaps,
    simulate_learner,
)
from kda.features.mastery.posterior import BktParameters

# base -> mid -> top, with `side` also feeding top.
ANCESTORS = {
    KnowledgeComponentId("mid"): [KnowledgeComponentId("base")],
    KnowledgeComponentId("top"): [
        KnowledgeComponentId("base"),
        KnowledgeComponentId("mid"),
        KnowledgeComponentId("side"),
    ],
}
COMPONENTS = [KnowledgeComponentId(n) for n in ("base", "mid", "side", "top")]
GRAPH = GraphView(ANCESTORS, COMPONENTS)

PARAMETERS = {
    KnowledgeComponentId(n): BktParameters(
        prior=Probability(0.4),
        learns=Probability(0.1),
        guesses=Probability(0.15),
        slips=Probability(0.08),
    )
    for n in ("base", "mid", "side", "top")
}


def kc(name: str) -> KnowledgeComponentId:
    return KnowledgeComponentId(name)


def learner(seed: int = 1, gap: str = "base") -> SimulatedLearner:
    return simulate_learner(
        student_id="sim1",
        true_gap=kc(gap),
        failed_component=kc("top"),
        graph=GRAPH,
        parameters=PARAMETERS,
        seed=seed,
    )


def test_the_injected_gap_and_its_dependents_are_unmastered() -> None:
    """Removing `base` must also unseat `mid` and `top`, which rest on it."""
    simulated = learner(gap="base")

    assert not simulated.has_mastered(kc("base"))
    assert not simulated.has_mastered(kc("mid"))
    assert not simulated.has_mastered(kc("top"))
    # `side` does not depend on `base`, so it stays known.
    assert simulated.has_mastered(kc("side"))


def test_a_gap_deeper_in_one_branch_leaves_the_other_intact() -> None:
    simulated = learner(gap="side")

    assert simulated.has_mastered(kc("base"))
    assert simulated.has_mastered(kc("mid"))
    assert not simulated.has_mastered(kc("side"))


def test_a_master_answers_better_than_a_non_master() -> None:
    """Responses come from the component's own parameters, not from fixed rates."""
    simulated = learner(gap="base", seed=7)
    responses = simulated.responses

    mastered_rate = sum(responses[("sim1", kc("side"))]) / len(responses[("sim1", kc("side"))])
    unmastered_rate = sum(responses[("sim1", kc("base"))]) / len(responses[("sim1", kc("base"))])

    assert mastered_rate > unmastered_rate


def test_simulation_is_reproducible_for_a_seed() -> None:
    assert learner(seed=42).responses == learner(seed=42).responses


def test_a_different_seed_gives_different_responses() -> None:
    assert learner(seed=1).responses != learner(seed=2).responses


def test_only_relevant_components_get_responses() -> None:
    simulated = learner(gap="base")
    named = {component for _, component in simulated.responses}
    assert named == {kc("base"), kc("mid"), kc("side"), kc("top")}


def test_injected_gaps_are_drawn_only_from_estimable_ancestors() -> None:
    """A gap at a component with no parameters would measure the fallback, not the tracer."""
    partial = {kc("base"): PARAMETERS[kc("base")]}

    chosen = choose_injected_gaps(kc("top"), GRAPH, partial, count=5, seed=3)

    assert chosen == (kc("base"),)


def test_choosing_gaps_is_reproducible() -> None:
    first = choose_injected_gaps(kc("top"), GRAPH, PARAMETERS, count=2, seed=11)
    second = choose_injected_gaps(kc("top"), GRAPH, PARAMETERS, count=2, seed=11)
    assert first == second


def test_no_estimable_ancestor_yields_no_gaps() -> None:
    assert choose_injected_gaps(kc("top"), GRAPH, {}, count=3, seed=1) == ()
