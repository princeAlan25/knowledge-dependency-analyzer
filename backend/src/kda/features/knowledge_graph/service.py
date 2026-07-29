import hashlib
from dataclasses import dataclass
from pathlib import Path

import structlog

from kda.features.knowledge_graph.graph import GraphStatistics, PrerequisiteGraph
from kda.features.knowledge_graph.junyi import read_exercise_table
from kda.features.knowledge_graph.repository import KnowledgeGraphRepository

logger = structlog.get_logger(__name__)

_CHECKSUM_CHUNK_BYTES = 1 << 20


@dataclass(frozen=True, slots=True)
class IngestionReport:
    source: Path
    source_sha256: str
    statistics: GraphStatistics


def build_graph(exercise_table_path: Path) -> tuple[PrerequisiteGraph, str]:
    """Parse and validate the exercise table without touching the database."""
    table = read_exercise_table(exercise_table_path)
    graph = PrerequisiteGraph(components=table.component_ids, edges=table.edges())
    return graph, sha256_of(exercise_table_path)


def ingest_exercise_table(
    exercise_table_path: Path,
    repository: KnowledgeGraphRepository,
) -> IngestionReport:
    """Parse, validate as a DAG, then persist. Nothing is written if validation fails."""
    table = read_exercise_table(exercise_table_path)
    graph = PrerequisiteGraph(components=table.component_ids, edges=table.edges())
    statistics = graph.statistics()

    repository.replace_all(table)

    checksum = sha256_of(exercise_table_path)
    logger.info(
        "junyi_exercise_table_ingested",
        source=str(exercise_table_path),
        source_sha256=checksum,
        component_count=statistics.component_count,
        edge_count=statistics.edge_count,
        root_count=statistics.root_count,
        leaf_count=statistics.leaf_count,
        isolated_count=statistics.isolated_count,
        max_depth=statistics.max_depth,
    )
    return IngestionReport(
        source=exercise_table_path, source_sha256=checksum, statistics=statistics
    )


def sha256_of(path: Path) -> str:
    """Identifies exactly which file produced a result, as section 3 of the charter requires."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(_CHECKSUM_CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()
