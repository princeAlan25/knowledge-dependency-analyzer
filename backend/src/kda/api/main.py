"""The composition root. Wires feature routers and cross-cutting concerns, nothing else.

No business logic lives here by design: a reader should be able to see the whole HTTP surface
of the system in one short file, and each slice should be removable without touching anything
but its one line below.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI

from kda.api.dependencies import (
    get_bank_reader,
    get_curriculum_repository,
    get_diagnosis_runner,
    get_evaluation_results_dir,
    get_evidence_reader,
    get_explainer,
    get_graph,
    get_journey_reader,
    get_known_components,
    get_learner_lister,
    get_learner_repository,
    get_mark_bounds_reader,
    get_reserved_codes,
    get_tracer_factory,
)
from kda.api.errors import register_error_handlers
from kda.features.backward_tracing.router import build_router as build_backward_tracing_router
from kda.features.concept_bank.router import build_router as build_concept_bank_router
from kda.features.curriculum_authoring.router import build_router as build_curriculum_router
from kda.features.evaluation_results.router import build_router as build_evaluation_router
from kda.features.explanations.router import build_router as build_explanations_router
from kda.features.knowledge_graph.router import build_router as build_knowledge_graph_router
from kda.features.learners.router import build_router as build_learners_router
from kda.features.mastery import verify_mastery_backend
from kda.platform.logging import configure_logging

logger = structlog.get_logger(__name__)

API_PREFIX = "/api/v1"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    # Refuse to start on a pyBKT build whose EM silently produces NaN. Serving a mastery
    # estimate from it would be worse than not serving at all. See ADR-0003.
    backend = verify_mastery_backend()
    logger.info("api_started", mastery_backend=backend.value)
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Knowledge Dependency Analyzer",
        version="0.1.0",
        summary=(
            "Traces a learner's failure back through a prerequisite graph to the earliest "
            "concept they have not mastered."
        ),
        lifespan=lifespan,
    )
    register_error_handlers(app)
    app.include_router(build_backward_tracing_router(get_tracer_factory), prefix=API_PREFIX)
    app.include_router(build_knowledge_graph_router(get_graph), prefix=API_PREFIX)
    app.include_router(
        build_concept_bank_router(get_bank_reader, get_journey_reader, get_learner_lister),
        prefix=API_PREFIX,
    )
    app.include_router(build_curriculum_router(get_curriculum_repository), prefix=API_PREFIX)
    app.include_router(build_evaluation_router(get_evaluation_results_dir), prefix=API_PREFIX)
    app.include_router(build_explanations_router(get_explainer), prefix=API_PREFIX)
    app.include_router(
        build_learners_router(
            get_learner_repository,
            get_reserved_codes,
            get_known_components,
            get_diagnosis_runner(),
            get_evidence_reader(),
            get_mark_bounds_reader(),
        ),
        prefix=API_PREFIX,
    )

    @app.get("/health", tags=["operations"], summary="Liveness and mastery backend check")
    def health() -> dict[str, str]:
        return {"status": "ok", "mastery_backend": verify_mastery_backend().value}

    return app


app = create_app()
