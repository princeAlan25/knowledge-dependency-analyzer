from datetime import datetime

from pydantic import BaseModel, Field

from kda.features.curriculum_authoring.agreement import (
    InterRaterAgreement,
    ModelExpertAgreement,
)
from kda.features.curriculum_authoring.proposals import ConceptList, EdgeProposal
from kda.features.curriculum_authoring.refinement import RemovedEdge
from kda.features.curriculum_authoring.review import EdgeReview, Verdict


class ConceptResponse(BaseModel):
    concept_id: str
    display_name: str = Field(description="The name as written in the syllabus")


class ProvenanceResponse(BaseModel):
    """What produced this proposal.

    Sent to the review screen rather than kept server-side: a lecturer judging a proposal is
    entitled to see what actually said it, and the raw response is what lets them tell a
    confident answer from a hedged one the parser flattened.
    """

    model: str
    prompt_version: str
    temperature: float
    requested_at: datetime
    raw_response: str


class CandidateEdgeResponse(BaseModel):
    prerequisite_id: str
    dependent_id: str
    relation: str
    confidence: float
    provenance: ProvenanceResponse

    @classmethod
    def of(cls, proposal: EdgeProposal) -> "CandidateEdgeResponse":
        return cls(
            prerequisite_id=proposal.prerequisite,
            dependent_id=proposal.dependent,
            relation=proposal.relation.value,
            confidence=proposal.confidence.value,
            provenance=ProvenanceResponse(
                model=proposal.provenance.model,
                prompt_version=proposal.provenance.prompt_version,
                temperature=proposal.provenance.temperature,
                requested_at=proposal.provenance.requested_at,
                raw_response=proposal.provenance.raw_response,
            ),
        )


class RemovedEdgeResponse(BaseModel):
    """An edge refinement cut before the lecturer saw the candidate.

    Shown rather than hidden. The lecturer is judging what the model proposed, and a stage
    that quietly tidied the proposals first would have them reviewing the pipeline instead.
    """

    prerequisite_id: str
    dependent_id: str
    reason: str
    detail: str
    confidence: float

    @classmethod
    def of(cls, removed: RemovedEdge) -> "RemovedEdgeResponse":
        return cls(
            prerequisite_id=removed.prerequisite,
            dependent_id=removed.dependent,
            reason=removed.reason.value,
            detail=removed.detail,
            confidence=removed.proposal.confidence.value,
        )


class CandidateResponse(BaseModel):
    sub_domain: str
    source: str = Field(description="The syllabus section this concept list came from")
    concepts: list[ConceptResponse]
    edges: list[CandidateEdgeResponse]
    removed: list[RemovedEdgeResponse]

    @classmethod
    def of(
        cls,
        concepts: ConceptList,
        display_names: dict[str, str],
        edges: tuple[EdgeProposal, ...],
        removed: tuple[RemovedEdge, ...],
    ) -> "CandidateResponse":
        return cls(
            sub_domain=concepts.sub_domain,
            source=concepts.source,
            concepts=[
                ConceptResponse(
                    concept_id=concept,
                    display_name=display_names.get(str(concept), str(concept)),
                )
                for concept in concepts.concepts
            ],
            edges=[CandidateEdgeResponse.of(edge) for edge in edges],
            removed=[RemovedEdgeResponse.of(entry) for entry in removed],
        )


class ReviewRequest(BaseModel):
    reviewer: str = Field(min_length=1, max_length=64)
    prerequisite_id: str = Field(min_length=1, max_length=128)
    dependent_id: str = Field(min_length=1, max_length=128)
    verdict: Verdict
    note: str = Field(default="", max_length=2000)


class ReviewResponse(BaseModel):
    reviewer: str
    prerequisite_id: str
    dependent_id: str
    verdict: str
    note: str
    reviewed_at: datetime

    @classmethod
    def of(cls, review: EdgeReview) -> "ReviewResponse":
        return cls(
            reviewer=review.reviewer,
            prerequisite_id=review.prerequisite,
            dependent_id=review.dependent,
            verdict=review.verdict.value,
            note=review.note,
            reviewed_at=review.reviewed_at,
        )


class ModelExpertAgreementResponse(BaseModel):
    reviewer: str
    reviewed: int
    accepted: int
    rejected: int
    reversed_count: int
    proposed: int
    acceptance_rate: float
    direction_error_rate: float = Field(
        description="Of the relations the expert agreed exist, how many the model reversed"
    )
    coverage: float

    @classmethod
    def of(cls, result: ModelExpertAgreement) -> "ModelExpertAgreementResponse":
        return cls(
            reviewer=result.reviewer,
            reviewed=result.reviewed,
            accepted=result.accepted,
            rejected=result.rejected,
            reversed_count=result.reversed_count,
            proposed=result.proposed,
            acceptance_rate=result.acceptance_rate,
            direction_error_rate=result.direction_error_rate,
            coverage=result.coverage,
        )


class InterRaterAgreementResponse(BaseModel):
    first: str
    second: str
    compared: int
    agreed: int
    raw_agreement: float
    kappa: float

    @classmethod
    def of(cls, result: InterRaterAgreement) -> "InterRaterAgreementResponse":
        return cls(
            first=result.first,
            second=result.second,
            compared=result.compared,
            agreed=result.agreed,
            raw_agreement=result.raw_agreement,
            kappa=result.kappa,
        )


class AgreementResponse(BaseModel):
    """Both statistics, and a note when the second cannot be computed.

    They answer different questions and must not be conflated: the first is how often the
    expert accepted what the model proposed, the second how often two experts agreed with
    each other. With one reviewer the second is absent rather than zero.
    """

    sub_domain: str
    model_expert: list[ModelExpertAgreementResponse]
    inter_rater: list[InterRaterAgreementResponse]
    inter_rater_note: str | None = None
