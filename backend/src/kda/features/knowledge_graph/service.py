import hashlib
from dataclasses import dataclass
from pathlib import Path

import structlog

from kda.features.knowledge_graph.graph import GraphStatistics, PrerequisiteGraph
from kda.features.knowledge_graph.junyi import ExerciseTable, read_exercise_table
from kda.features.knowledge_graph.preprocessing import ExcludedEdge, apply_exclusions
from kda.features.knowledge_graph.repository import KnowledgeGraphRepository

logger = structlog.get_logger(__name__)

_CHECKSUM_CHUNK_BYTES = 1 << 20


@dataclass(frozen=True, slots=True)
class IngestionReport:
    source: Path
    source_sha256: str
    statistics: GraphStatistics
    excluded_edges: tuple[ExcludedEdge, ...]


@dataclass(frozen=True, slots=True)
class _PreparedGraph:
    table: ExerciseTable
    graph: PrerequisiteGraph
    report: IngestionReport


def build_graph(exercise_table_path: Path) -> tuple[PrerequisiteGraph, IngestionReport]:
    """Parse, apply the documented exclusions, and validate, without touching the database."""
    prepared = _prepare(exercise_table_path)
    return prepared.graph, prepared.report


def ingest_exercise_table(
    exercise_table_path: Path,
    repository: KnowledgeGraphRepository,
) -> IngestionReport:
    """Parse, validate as a DAG, then persist. Nothing is written if validation fails."""
    prepared = _prepare(exercise_table_path)
    repository.replace_all(
        exercises=prepared.table.exercises,
        edges=prepared.graph.edges,
    )

    report = prepared.report
    logger.info(
        "junyi_exercise_table_ingested",
        source=str(exercise_table_path),
        source_sha256=report.source_sha256,
        excluded_edge_count=len(report.excluded_edges),
        component_count=report.statistics.component_count,
        edge_count=report.statistics.edge_count,
        root_count=report.statistics.root_count,
        leaf_count=report.statistics.leaf_count,
        isolated_count=report.statistics.isolated_count,
        max_depth=report.statistics.max_depth,
    )
    return report


def _prepare(exercise_table_path: Path) -> _PreparedGraph:
    table = read_exercise_table(exercise_table_path)
    exclusions = apply_exclusions(table.edges())

    for excluded in exclusions.excluded:
        logger.info(
            "prerequisite_edge_excluded",
            prerequisite=excluded.edge.prerequisite,
            dependent=excluded.edge.dependent,
            reason=excluded.reason,
        )
    for stale in exclusions.unmatched:
        logger.warning(
            "declared_exclusion_matched_nothing",
            prerequisite=stale.prerequisite,
            dependent=stale.dependent,
        )

    graph = PrerequisiteGraph(components=table.component_ids, edges=exclusions.kept)
    return _PreparedGraph(
        table=table,
        graph=graph,
        report=IngestionReport(
            source=exercise_table_path,
            source_sha256=sha256_of(exercise_table_path),
            statistics=graph.statistics(),
            excluded_edges=exclusions.excluded,
        ),
    )


def sha256_of(path: Path) -> str:
    """Identifies exactly which file produced a result, as section 3 of the charter requires."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(_CHECKSUM_CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()
