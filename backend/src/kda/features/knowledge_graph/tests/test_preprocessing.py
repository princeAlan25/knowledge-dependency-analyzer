from kda.domain import KnowledgeComponentId
from kda.features.knowledge_graph import EXCLUDED_EDGES, PrerequisiteEdge, apply_exclusions


def edge(prerequisite: str, dependent: str) -> PrerequisiteEdge:
    return PrerequisiteEdge(
        prerequisite=KnowledgeComponentId(prerequisite),
        dependent=KnowledgeComponentId(dependent),
    )


def test_self_prerequisites_are_excluded() -> None:
    result = apply_exclusions([edge("a", "a"), edge("a", "b")])
    assert result.kept == (edge("a", "b"),)
    assert len(result.excluded) == 1
    assert result.excluded[0].edge == edge("a", "a")


def test_listed_edges_are_excluded_with_their_reason() -> None:
    listed = next(iter(EXCLUDED_EDGES))
    result = apply_exclusions([listed, edge("a", "b")])

    assert result.kept == (edge("a", "b"),)
    assert result.excluded[0].edge == listed
    assert result.excluded[0].reason == EXCLUDED_EDGES[listed]
    assert result.unmatched == ()


def test_a_listed_edge_absent_from_the_data_is_reported_as_unmatched() -> None:
    result = apply_exclusions([edge("a", "b")])
    assert result.kept == (edge("a", "b"),)
    assert set(result.unmatched) == set(EXCLUDED_EDGES)


def test_nothing_is_excluded_from_an_ordinary_edge_set() -> None:
    edges = [edge("a", "b"), edge("b", "c")]
    result = apply_exclusions(edges)
    assert result.kept == tuple(edges)
    assert result.excluded == ()


def test_every_listed_exclusion_names_its_justification() -> None:
    """A silent exclusion would be an undocumented preprocessing decision."""
    for reason in EXCLUDED_EDGES.values():
        assert "ADR-0005" in reason
        assert len(reason) > 60
