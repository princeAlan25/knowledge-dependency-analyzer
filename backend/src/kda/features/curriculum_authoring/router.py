"""The HTTP boundary for reviewing a candidate curriculum.

Built by the composition root and handed a repository factory, for the reason set out in the
backward tracing router: a slice must not import `kda.api` to find its dependencies.
"""

from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, status

from kda.domain import KnowledgeComponentId
from kda.features.curriculum_authoring.agreement import (
    available_pairings,
    inter_rater_agreement,
    model_expert_agreement,
)
from kda.features.curriculum_authoring.errors import UnknownSubDomainError
from kda.features.curriculum_authoring.refinement import CandidateGraph
from kda.features.curriculum_authoring.repository import CurriculumRepository
from kda.features.curriculum_authoring.review import EdgeReview, reviewers_of
from kda.features.curriculum_authoring.schemas import (
    AgreementResponse,
    CandidateResponse,
    InterRaterAgreementResponse,
    ModelExpertAgreementResponse,
    ReviewRequest,
    ReviewResponse,
)
from kda.features.knowledge_graph import PrerequisiteEdge, PrerequisiteGraph

# The provider is a generator: it yields a repository and closes its session afterwards, so
# what the endpoints receive is the repository rather than the generator. Both types appear
# below for that reason, and neither is a mistake.
RepositoryProvider = Callable[[], Iterator[CurriculumRepository]]

SINGLE_REVIEWER_NOTE = (
    "Not computed: one reviewer only. Inter-rater agreement needs two experts, and a single "
    "review cannot show whether the task is well enough defined for the acceptance rates "
    "above to mean anything."
)
NO_REVIEWER_NOTE = "Not computed: nothing has been reviewed yet."


def build_router(repository_provider: RepositoryProvider) -> APIRouter:
    router = APIRouter(prefix="/curriculum", tags=["curriculum-authoring"])

    @router.get(
        "/{sub_domain}",
        response_model=CandidateResponse,
        status_code=status.HTTP_200_OK,
        summary="The candidate graph for review, with what was removed and why",
        responses={404: {"description": "no candidate has been imported for this sub-domain"}},
    )
    def read_candidate(
        sub_domain: str,
        repository: Annotated[CurriculumRepository, Depends(repository_provider)],
    ) -> CandidateResponse:
        concepts = repository.load_concepts(sub_domain)
        if concepts is None:
            raise UnknownSubDomainError(sub_domain)
        return CandidateResponse.of(
            concepts=concepts,
            display_names=repository.display_names(sub_domain),
            edges=repository.load_candidate_edges(sub_domain),
            removed=repository.load_removed_edges(sub_domain),
        )

    @router.get(
        "/{sub_domain}/reviews",
        response_model=list[ReviewResponse],
        status_code=status.HTTP_200_OK,
        summary="Every verdict recorded for this sub-domain",
    )
    def read_reviews(
        sub_domain: str,
        repository: Annotated[CurriculumRepository, Depends(repository_provider)],
    ) -> list[ReviewResponse]:
        return [ReviewResponse.of(review) for review in repository.load_reviews(sub_domain)]

    @router.put(
        "/{sub_domain}/reviews",
        response_model=ReviewResponse,
        status_code=status.HTTP_200_OK,
        summary="Record or change one reviewer's verdict on one edge",
    )
    def record_review(
        sub_domain: str,
        request: ReviewRequest,
        repository: Annotated[CurriculumRepository, Depends(repository_provider)],
    ) -> ReviewResponse:
        """PUT rather than POST: a reviewer's verdict on an edge is a value at a known key.

        Sending it twice leaves one verdict, not two, which is what a lecturer changing their
        mind halfway through a list should produce.
        """
        review = EdgeReview(
            reviewer=request.reviewer,
            prerequisite=KnowledgeComponentId(request.prerequisite_id),
            dependent=KnowledgeComponentId(request.dependent_id),
            verdict=request.verdict,
            reviewed_at=datetime.now(UTC),
            note=request.note,
        )
        repository.record_review(sub_domain, review)
        return ReviewResponse.of(review)

    @router.get(
        "/{sub_domain}/agreement",
        response_model=AgreementResponse,
        status_code=status.HTTP_200_OK,
        summary="Model-expert agreement per reviewer, and inter-rater agreement per pair",
        responses={404: {"description": "no candidate has been imported for this sub-domain"}},
    )
    def read_agreement(
        sub_domain: str,
        repository: Annotated[CurriculumRepository, Depends(repository_provider)],
    ) -> AgreementResponse:
        concepts = repository.load_concepts(sub_domain)
        if concepts is None:
            raise UnknownSubDomainError(sub_domain)

        edges = repository.load_candidate_edges(sub_domain)
        reviews = repository.load_reviews(sub_domain)
        candidate = CandidateGraph(
            concepts=concepts,
            graph=PrerequisiteGraph(
                components=concepts.concepts,
                edges=[
                    PrerequisiteEdge(prerequisite=e.prerequisite, dependent=e.dependent)
                    for e in edges
                ],
            ),
            kept=edges,
            removed=(),
        )

        pairings = available_pairings(reviews)
        note: str | None = None
        if not reviews:
            note = NO_REVIEWER_NOTE
        elif not pairings:
            note = SINGLE_REVIEWER_NOTE

        return AgreementResponse(
            sub_domain=sub_domain,
            model_expert=[
                ModelExpertAgreementResponse.of(
                    model_expert_agreement(candidate, reviews, reviewer)
                )
                for reviewer in reviewers_of(reviews)
            ],
            inter_rater=[
                InterRaterAgreementResponse.of(inter_rater_agreement(reviews, first, second))
                for first, second in pairings
            ],
            inter_rater_note=note,
        )

    return router
