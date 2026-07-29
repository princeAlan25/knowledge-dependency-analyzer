from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from kda.domain import KnowledgeComponentId
from kda.features.knowledge_graph.graph import PrerequisiteEdge

SELF_PREREQUISITE_REASON = (
    "an exercise cannot be its own prerequisite; the published table contains two such rows"
)


def _edge(prerequisite: str, dependent: str) -> PrerequisiteEdge:
    return PrerequisiteEdge(
        prerequisite=KnowledgeComponentId(prerequisite),
        dependent=KnowledgeComponentId(dependent),
    )


# Edges removed from the published relation, each with the reason it is removed. They are
# listed individually rather than produced by a cycle-breaking heuristic: a heuristic picks
# whichever edge it happens to reach first, so its output can change with iteration order or
# a networkx upgrade, and the graph every downstream number rests on would not be
# reproducible. Adding to this list is a preprocessing decision and belongs in ADR-0005.
EXCLUDED_EDGES: Mapping[PrerequisiteEdge, str] = {
    _edge("simplifying_radicals", "adding_and_subtracting_radicals"): (
        "closes a three-cycle with adding_and_subtracting_radicals and "
        "radical_multiplication_and_division. relationship_annotation_training.csv scores the "
        "opposite direction at 7.56 out of 9 across nine annotators, so this is the direction "
        "the dataset's own ground truth contradicts. See ADR-0005."
    ),
}


@dataclass(frozen=True, slots=True)
class ExcludedEdge:
    edge: PrerequisiteEdge
    reason: str


@dataclass(frozen=True, slots=True)
class ExclusionResult:
    kept: tuple[PrerequisiteEdge, ...]
    excluded: tuple[ExcludedEdge, ...]
    # A listed exclusion that matched nothing means the list has drifted from the data, which
    # is worth surfacing rather than ignoring: it usually means the source file changed.
    unmatched: tuple[PrerequisiteEdge, ...]


def apply_exclusions(edges: Iterable[PrerequisiteEdge]) -> ExclusionResult:
    kept: list[PrerequisiteEdge] = []
    excluded: list[ExcludedEdge] = []
    matched: set[PrerequisiteEdge] = set()

    for edge in edges:
        if edge.prerequisite == edge.dependent:
            excluded.append(ExcludedEdge(edge=edge, reason=SELF_PREREQUISITE_REASON))
            continue
        reason = EXCLUDED_EDGES.get(edge)
        if reason is not None:
            excluded.append(ExcludedEdge(edge=edge, reason=reason))
            matched.add(edge)
            continue
        kept.append(edge)

    unmatched = tuple(
        sorted(set(EXCLUDED_EDGES) - matched, key=lambda e: (e.prerequisite, e.dependent))
    )
    return ExclusionResult(kept=tuple(kept), excluded=tuple(excluded), unmatched=unmatched)
