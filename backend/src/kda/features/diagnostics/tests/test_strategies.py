"""What each comparator is entitled to claim, and what would invalidate the comparison.

The risk these guard against is subtle. A baseline that is accidentally weaker than it should
be - allowed to name concepts the gap could never sit at, or scored under a different rule than
the tracer - makes the tracer look better than it is, and nothing in the numbers would show it.
So the properties tested here are mostly about fairness rather than about correctness.
"""

import pytest

from kda.domain import KnowledgeComponentId, Probability
from kda.features.diagnostics.simulation import GraphView, SimulatedLearner, simulate_learner
from kda.features.diagnostics.strategies import (
    BackwardWalk,
    DeepestEstimableAncestor,
    ExhaustiveEarliestUnmastered,
    LocalisationStrategy,
    RandomEstimableAncestor,
    ReteachFailedComponent,
    earliest_of,
    estimable_ancestors,
)
from kda.features.knowledge_graph import PrerequisiteEdge, PrerequisiteGraph
from kda.features.mastery.posterior import BktParameters
from kda.features.mastery.repository import FITTED, StoredParameters

THRESHOLD = Probability(0.95)
SEED = 20260801


def kc(name: str) -> KnowledgeComponentId:
    return KnowledgeComponentId(name)


# base -> mid -> top, with `side` also feeding top. `base` is the only root.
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

PARAMETERS = BktParameters(
    prior=Probability(0.4),
    learns=Probability(0.05),
    guesses=Probability(0.10),
    slips=Probability(0.05),
)
BY_COMPONENT = dict.fromkeys(COMPONENTS, PARAMETERS)


def stored(
    components: list[KnowledgeComponentId] | None = None,
) -> dict[KnowledgeComponentId, StoredParameters]:
    return {
        component: StoredParameters(
            component=component,
            parameters=PARAMETERS,
            source=FITTED,
            students=100,
            opportunities=2000,
        )
        for component in (COMPONENTS if components is None else components)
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


def test_only_ancestors_the_gap_could_have_been_placed_at_may_be_named() -> None:
    """The failed concept is not among them, and neither is anything off the path."""
    assert estimable_ancestors(learner(), VIEW, stored()) == (kc("base"), kc("mid"), kc("side"))


def test_a_concept_without_parameters_is_not_offered_to_any_strategy() -> None:
    """Gaps are only injected at estimable ancestors, so baselines must be held to the same set."""
    without_side = stored([kc("base"), kc("mid"), kc("top")])

    assert estimable_ancestors(learner(), VIEW, without_side) == (kc("base"), kc("mid"))


def test_the_earliest_of_a_set_is_the_one_nothing_else_precedes() -> None:
    assert earliest_of([kc("mid"), kc("base")], VIEW) == kc("base")
    assert earliest_of([kc("mid"), kc("side")], VIEW) == kc("mid")
    assert earliest_of([], VIEW) is None


def test_reteaching_the_failed_concept_asks_the_learner_nothing() -> None:
    diagnosis = ReteachFailedComponent().diagnose(learner(), budget=50)

    assert diagnosis.named_gap == kc("top")
    assert diagnosis.probes_served == 0
    assert diagnosis.components_assessed == 0


def test_reteaching_the_failed_concept_can_never_be_right_here() -> None:
    """Stated as a test because the baseline's zero is a property of the design, not a result.

    The study injects the gap at an ancestor, so this strategy is wrong by construction. Anyone
    reading its 0% has to know that is what the simulation guarantees rather than what the
    strategy was measured to do.
    """
    subject = ReteachFailedComponent()

    for gap in ("base", "mid", "side"):
        trial = learner(gap=gap)
        assert subject.diagnose(trial, budget=50).named_gap != trial.true_gap


def test_a_random_ancestor_is_drawn_from_the_permitted_set() -> None:
    diagnosis = RandomEstimableAncestor(view=VIEW, stored=stored(), seed=SEED).diagnose(
        learner(), budget=50
    )

    assert diagnosis.named_gap in estimable_ancestors(learner(), VIEW, stored())
    assert diagnosis.probes_served == 0


def test_the_random_draw_is_the_same_on_every_run() -> None:
    """A baseline that moved between runs would make the comparison unreproducible."""
    subject = RandomEstimableAncestor(view=VIEW, stored=stored(), seed=SEED)

    drawn = {subject.diagnose(learner(), budget=50).named_gap for _ in range(20)}

    assert len(drawn) == 1


def test_the_random_draw_does_not_depend_on_the_budget() -> None:
    subject = RandomEstimableAncestor(view=VIEW, stored=stored(), seed=SEED)

    assert (
        subject.diagnose(learner(), budget=5).named_gap
        == subject.diagnose(learner(), budget=500).named_gap
    )


def test_the_deepest_ancestor_is_the_foundation_of_the_permitted_set() -> None:
    diagnosis = DeepestEstimableAncestor(view=VIEW, stored=stored()).diagnose(learner(), budget=50)

    assert diagnosis.named_gap == kc("base")
    assert diagnosis.probes_served == 0


def test_exhaustive_search_assesses_every_permitted_ancestor() -> None:
    diagnosis = ExhaustiveEarliestUnmastered(
        view=VIEW, stored=stored(), pooled=PARAMETERS, threshold=THRESHOLD
    ).diagnose(learner(), budget=500)

    assert diagnosis.components_assessed == 3
    assert diagnosis.probes_served > 0


def test_exhaustive_search_finds_the_injected_gap_when_probes_are_plentiful() -> None:
    diagnosis = ExhaustiveEarliestUnmastered(
        view=VIEW, stored=stored(), pooled=PARAMETERS, threshold=THRESHOLD
    ).diagnose(learner(gap="mid"), budget=500)

    assert diagnosis.named_gap == kc("mid")


def test_exhaustive_search_is_still_bound_by_the_budget() -> None:
    """It sees more evidence than the tracer, but it is not an oracle: it pays for every probe."""
    diagnosis = ExhaustiveEarliestUnmastered(
        view=VIEW, stored=stored(), pooled=PARAMETERS, threshold=THRESHOLD
    ).diagnose(learner(), budget=2)

    assert diagnosis.probes_served <= 2
    assert diagnosis.budget_exhausted


def test_exhaustive_search_never_asks_fewer_questions_than_the_walk() -> None:
    """The comparison's whole burden claim rests on this ordering holding."""
    trial = learner()
    walk = BackwardWalk(
        graph=GRAPH, stored=stored(), pooled=PARAMETERS, threshold=THRESHOLD
    ).diagnose(trial, budget=500)
    exhaustive = ExhaustiveEarliestUnmastered(
        view=VIEW, stored=stored(), pooled=PARAMETERS, threshold=THRESHOLD
    ).diagnose(trial, budget=500)

    assert exhaustive.components_assessed >= walk.components_assessed


@pytest.mark.parametrize("budget", [1, 5, 20, 500])
def test_no_strategy_ever_names_a_concept_outside_the_permitted_set(budget: int) -> None:
    """Except reteach_failed, which names the failed concept and is documented as always wrong."""
    trial = learner()
    permitted = set(estimable_ancestors(trial, VIEW, stored()))
    subjects: list[LocalisationStrategy] = [
        RandomEstimableAncestor(view=VIEW, stored=stored(), seed=SEED),
        DeepestEstimableAncestor(view=VIEW, stored=stored()),
        ExhaustiveEarliestUnmastered(
            view=VIEW, stored=stored(), pooled=PARAMETERS, threshold=THRESHOLD
        ),
    ]

    for subject in subjects:
        named = subject.diagnose(trial, budget=budget).named_gap
        assert named is None or named in permitted, f"{subject.name} named {named}"


def test_every_strategy_reports_its_own_name() -> None:
    """The artifact groups by this, so two strategies sharing a name would merge silently."""
    names = {
        ReteachFailedComponent().name,
        RandomEstimableAncestor(view=VIEW, stored=stored(), seed=SEED).name,
        DeepestEstimableAncestor(view=VIEW, stored=stored()).name,
        ExhaustiveEarliestUnmastered(
            view=VIEW, stored=stored(), pooled=PARAMETERS, threshold=THRESHOLD
        ).name,
        BackwardWalk(graph=GRAPH, stored=stored(), pooled=PARAMETERS, threshold=THRESHOLD).name,
    }

    assert len(names) == 5
