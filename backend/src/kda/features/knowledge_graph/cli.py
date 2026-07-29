import argparse
import sys
from pathlib import Path

import structlog

from kda.features.knowledge_graph.errors import KnowledgeGraphError
from kda.features.knowledge_graph.repository import SqlAlchemyKnowledgeGraphRepository
from kda.features.knowledge_graph.service import build_graph, ingest_exercise_table
from kda.platform.database import session_scope

logger = structlog.get_logger(__name__)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m kda.features.knowledge_graph.cli",
        description=(
            "Parse the Junyi exercise table, validate the prerequisite relation as a DAG, "
            "and replace the stored knowledge graph with it."
        ),
    )
    parser.add_argument(
        "exercise_table",
        type=Path,
        help="path to junyi_Exercise_table.csv",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="parse and validate without writing to the database",
    )
    arguments = parser.parse_args(argv)

    path: Path = arguments.exercise_table
    if not path.is_file():
        logger.error("exercise_table_not_found", path=str(path))
        return 2

    try:
        if arguments.dry_run:
            return _report_without_writing(path)
        with session_scope() as session:
            report = ingest_exercise_table(path, SqlAlchemyKnowledgeGraphRepository(session))
    except KnowledgeGraphError as error:
        # The message carries the offending components, which is what makes a rejected
        # dataset diagnosable rather than merely refused.
        logger.error("ingestion_rejected", error=type(error).__name__, detail=str(error))
        return 1

    logger.info("ingestion_complete", statistics=report.statistics.render())
    return 0


def _report_without_writing(path: Path) -> int:
    _graph, report = build_graph(path)
    logger.info(
        "dry_run_complete",
        source=str(path),
        source_sha256=report.source_sha256,
        excluded_edge_count=len(report.excluded_edges),
        statistics=report.statistics.render(),
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
