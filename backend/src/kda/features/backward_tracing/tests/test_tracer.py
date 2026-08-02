import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from kda.domain import KnowledgeComponentId, Probability
from kda.features.backward_tracing import (
    DEFAULT_DEPTH_LIMIT,
    BackwardTracer,
    Evidence,
    HaltReason,
    MasteryEvidence,
    TraceDepthExceededError,
    UnknownStartComponentError,
)
from kda.features.knowledge_graph import PrerequisiteEdge, PrerequisiteGraph

THRESHOLD = Probability(0.95)


def kc(name: str) -> KnowledgeComponentId:
    return KnowledgeComponentId(name)


def graph_of(components: list[str], edges: list[tuple[str, str]]) -> PrerequisiteGraph:
    return PrerequisiteGraph(
        components=[kc(name) for name in components],
        edges=[PrerequisiteEdge(prerequisite=kc(a), dependent=kc(b)) for a, b in edges],
    )


class StubMastery:
    """Posteriors supplied directly, so the tracer is tested without fitting anything."""

    def __init__(self, posteriors: dict[str, float], default: float = 0.99) -> None:
        self._posteriors = posteriors
        self._default = default
        self.queried: list[KnowledgeComponentId] = []

    def mastery(self, student_id: str, component: KnowledgeComponentId) -> MasteryEvidence:
        del student_id
        self.queried.append(component)
        value = self._posteriors.get(str(component), self._default)
        return MasteryEvidence(posterior=Probability(value), evidence=Evidence.FITTED)


def tracer_for(
    graph: PrerequisiteGraph,
    posteriors: dict[str, float],
    depth_limit: int = DEFAULT_DEPTH_LIMIT,
) -> tuple[BackwardTracer, StubMastery]:
    mastery = StubMastery(posteriors)
    return BackwardTracer(graph, mastery, THRESHOLD, depth_limit=depth_limit), mastery


def test_halts_at_the_earliest_unmastered_prerequisite() -> None:
    graph = graph_of(["a", "b", "c"], [("a", "b"), ("b", "c")])
    tracer, _ = tracer_for(graph, {"a": 0.2, "b": 0.3, "c": 0.1})

    result = tracer.trace("s1", kc("c"))

    assert result.gap == kc("a")
    assert result.halt_reason is HaltReason.GAP_FOUND


def test_stops_at_the_first_mastered_ancestor() -> None:
    """`a` is mastered, so the gap is `b`: unmastered, but resting on solid ground."""
    graph = graph_of(["a", "b", "c"], [("a", "b"), ("b", "c")])
    tracer, _ = tracer_for(graph, {"a": 0.99, "b": 0.3, "c": 0.1})

    assert tracer.trace("s1", kc("c")).gap == kc("b")


def test_a_mastered_start_yields_no_gap() -> None:
    graph = graph_of(["a", "b"], [("a", "b")])
    tracer, mastery = tracer_for(graph, {"b": 0.99})

    result = tracer.trace("s1", kc("b"))

    assert result.gap is None
    assert result.halt_reason is HaltReason.ALL_MASTERED
    # A mastered start ends the walk; its prerequisites are never queried.
    assert mastery.queried == [kc("b")]


def test_a_root_that_is_unmastered_is_itself_the_gap() -> None:
    graph = graph_of(["a"], [])
    tracer, _ = tracer_for(graph, {"a": 0.1})
    assert tracer.trace("s1", kc("a")).gap == kc("a")


def test_the_deepest_unmastered_branch_wins() -> None:
    """Two unmastered prerequisites; the walk must reach the earliest, not the first."""
    graph = graph_of(
        ["deep", "shallow", "mid", "top"],
        [("deep", "mid"), ("mid", "top"), ("shallow", "top")],
    )
    tracer, _ = tracer_for(graph, {"deep": 0.1, "mid": 0.2, "shallow": 0.3, "top": 0.1})

    assert tracer.trace("s1", kc("top")).gap == kc("deep")


def test_a_component_reachable_twice_is_assessed_once() -> None:
    graph = graph_of(
        ["base", "left", "right", "top"],
        [("base", "left"), ("base", "right"), ("left", "top"), ("right", "top")],
    )
    tracer, mastery = tracer_for(graph, {"base": 0.99, "left": 0.2, "right": 0.2, "top": 0.1})

    tracer.trace("s1", kc("top"))

    assert mastery.queried.count(kc("base")) == 1


def test_an_unknown_start_component_is_rejected() -> None:
    graph = graph_of(["a"], [])
    tracer, _ = tracer_for(graph, {})
    with pytest.raises(UnknownStartComponentError):
        tracer.trace("s1", kc("nowhere"))


def test_the_depth_limit_is_enforced() -> None:
    names = [f"kc{i}" for i in range(10)]
    edges = [(names[i], names[i + 1]) for i in range(9)]
    graph = graph_of(names, edges)
    tracer, _ = tracer_for(graph, dict.fromkeys(names, 0.1), depth_limit=3)

    with pytest.raises(TraceDepthExceededError):
        tracer.trace("s1", kc("kc9"))


def test_the_explanation_names_every_visited_component() -> None:
    graph = graph_of(["a", "b"], [("a", "b")])
    tracer, _ = tracer_for(graph, {"a": 0.1, "b": 0.1})

    explanation = tracer.trace("s1", kc("b")).explain()

    assert "a" in explanation
    assert "b" in explanation
    assert "earliest unmastered prerequisite: a" in explanation


def test_pooled_evidence_is_carried_into_the_trace() -> None:
    class PooledMastery:
        def mastery(self, student_id: str, component: KnowledgeComponentId) -> MasteryEvidence:
            del student_id, component
            return MasteryEvidence(posterior=Probability(0.4), evidence=Evidence.POOLED)

    graph = graph_of(["a"], [])
    tracer = BackwardTracer(graph, PooledMastery(), THRESHOLD)

    result = tracer.trace("s1", kc("a"))

    assert result.steps[0].evidence is Evidence.POOLED
    assert "pooled" in result.explain()


# A random DAG, built by only pointing edges from a lower index to a higher one.
@st.composite
def dags(draw: st.DrawFn) -> tuple[PrerequisiteGraph, list[str]]:
    size = draw(st.integers(min_value=1, max_value=14))
    names = [f"kc{i:02d}" for i in range(size)]
    candidates = [(i, j) for i in range(size) for j in range(size) if i < j]
    chosen = draw(st.lists(st.sampled_from(candidates), unique=True)) if candidates else []
    edges = [(names[i], names[j]) for i, j in chosen]
    return graph_of(names, edges), names


@given(dags(), st.data())
@settings(max_examples=200, deadline=None)
def test_the_walk_always_terminates_and_never_revisits(
    generated: tuple[PrerequisiteGraph, list[str]], data: st.DataObject
) -> None:
    graph, names = generated
    posteriors = {name: data.draw(st.floats(min_value=0.0, max_value=1.0)) for name in names}
    tracer, _ = tracer_for(graph, posteriors)

    result = tracer.trace("s1", kc(data.draw(st.sampled_from(names))))

    visited = [step.component for step in result.steps]
    assert len(visited) == len(set(visited))


@given(dags(), st.data())
@settings(max_examples=200, deadline=None)
def test_the_gap_is_unmastered_and_rests_on_mastered_ground(
    generated: tuple[PrerequisiteGraph, list[str]], data: st.DataObject
) -> None:
    """The halt condition, stated as a property rather than an example."""
    graph, names = generated
    posteriors = {name: data.draw(st.floats(min_value=0.0, max_value=1.0)) for name in names}
    tracer, _ = tracer_for(graph, posteriors)

    result = tracer.trace("s1", kc(data.draw(st.sampled_from(names))))

    if result.gap is None:
        return
    assert posteriors[str(result.gap)] < THRESHOLD.value
    for prerequisite in graph.direct_prerequisites(result.gap):
        assert posteriors[str(prerequisite)] >= THRESHOLD.value


@given(dags(), st.data())
@settings(max_examples=100, deadline=None)
def test_the_gap_is_the_start_or_one_of_its_ancestors(
    generated: tuple[PrerequisiteGraph, list[str]], data: st.DataObject
) -> None:
    graph, names = generated
    posteriors = {name: data.draw(st.floats(min_value=0.0, max_value=1.0)) for name in names}
    tracer, _ = tracer_for(graph, posteriors)
    start = kc(data.draw(st.sampled_from(names)))

    result = tracer.trace("s1", start)

    if result.gap is not None:
        assert result.gap == start or result.gap in graph.ancestors(start)


@given(dags(), st.data())
@settings(max_examples=100, deadline=None)
def test_tracing_is_deterministic(
    generated: tuple[PrerequisiteGraph, list[str]], data: st.DataObject
) -> None:
    graph, names = generated
    posteriors = {name: data.draw(st.floats(min_value=0.0, max_value=1.0)) for name in names}
    start = kc(data.draw(st.sampled_from(names)))

    first, _ = tracer_for(graph, posteriors)
    second, _ = tracer_for(graph, posteriors)

    assert first.trace("s1", start).gap == second.trace("s1", start).gap
