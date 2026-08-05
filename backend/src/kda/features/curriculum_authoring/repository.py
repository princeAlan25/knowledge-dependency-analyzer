"""Persistence for a candidate curriculum and its review.

The candidate is written once, by the import step, and read many times by reviewers. Verdicts
arrive one at a time as a lecturer works, so they upsert per reviewer per edge: a lecturer who
changes their mind about an edge leaves one row saying what they now think, not two rows
disagreeing.
"""

from collections.abc import Iterable, Sequence
from typing import Protocol

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from kda.domain import KnowledgeComponentId, Probability
from kda.features.curriculum_authoring.models import (
    CurriculumCandidateEdgeRow,
    CurriculumConceptRow,
    CurriculumEdgeReviewRow,
    CurriculumSubDomainRow,
)
from kda.features.curriculum_authoring.proposals import (
    ConceptList,
    EdgeProposal,
    ProposalProvenance,
    Relation,
)
from kda.features.curriculum_authoring.refinement import (
    CandidateGraph,
    RemovalReason,
    RemovedEdge,
)
from kda.features.curriculum_authoring.review import EdgeReview, Verdict


class CurriculumRepository(Protocol):
    def store_candidate(self, candidate: CandidateGraph, display_names: dict[str, str]) -> None:
        """Replace everything held for this sub-domain with this candidate."""

    def load_concepts(self, sub_domain: str) -> ConceptList | None: ...

    def load_candidate_edges(self, sub_domain: str) -> tuple[EdgeProposal, ...]: ...

    def load_removed_edges(self, sub_domain: str) -> tuple[RemovedEdge, ...]: ...

    def display_names(self, sub_domain: str) -> dict[str, str]: ...

    def record_review(self, sub_domain: str, review: EdgeReview) -> None: ...

    def load_reviews(self, sub_domain: str) -> tuple[EdgeReview, ...]: ...


class SqlAlchemyCurriculumRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def store_candidate(self, candidate: CandidateGraph, display_names: dict[str, str]) -> None:
        """Replace the candidate, not the sub-domain, and never the reviews.

        A re-import means the concept list or the proposals changed, and merging would leave
        edges from a previous run standing beside the new ones with nothing to say which was
        which. So concepts and candidate edges are cleared and rewritten.

        The sub-domain row is updated in place rather than deleted and recreated. It is the
        parent of `curriculum_edge_review` under ON DELETE CASCADE, so deleting it takes every
        expert verdict with it - the one thing here that cannot be regenerated, being an
        afternoon of a lecturer's judgement and the evidence this phase exists to collect.

        An earlier version did delete it. The test that should have caught that passed anyway,
        because the throwaway test database was built from models that were missing the foreign
        key the migration had already created; the test schema and the real schema disagreed,
        and the test was checking the wrong one. Reconciling them surfaced it.
        """
        sub_domain = candidate.concepts.sub_domain

        # Cleared explicitly rather than left to a cascade, so what a re-import removes is
        # stated here rather than inferred from constraints in another file.
        self._session.execute(
            delete(CurriculumCandidateEdgeRow).where(
                CurriculumCandidateEdgeRow.sub_domain_id == sub_domain
            )
        )
        self._session.execute(
            delete(CurriculumConceptRow).where(CurriculumConceptRow.sub_domain_id == sub_domain)
        )
        self._session.flush()

        # Each level is flushed before the one that references it. The unit of work orders
        # inserts by `relationship()`, and there are none here by design - these tables are
        # written once by an import and read by identifier, so relationships would add lazy
        # loading and cascade behaviour nothing needs. Without them a bare foreign key does
        # not make SQLAlchemy insert the parent first, and it will happily attempt the child
        # and fail on the constraint. Flushing between the levels states the order outright.
        existing = self._session.get(CurriculumSubDomainRow, sub_domain)
        if existing is None:
            self._session.add(
                CurriculumSubDomainRow(id=sub_domain, source=candidate.concepts.source)
            )
        else:
            existing.source = candidate.concepts.source
        self._session.flush()

        self._session.add_all(
            CurriculumConceptRow(
                sub_domain_id=sub_domain,
                concept_id=concept,
                display_name=display_names.get(str(concept), str(concept)),
            )
            for concept in candidate.concepts.concepts
        )
        self._session.flush()

        removals = {
            (removed.prerequisite, removed.dependent): removed for removed in candidate.removed
        }
        self._session.add_all(
            _to_edge_row(sub_domain, proposal, removals.get(proposal.pair))
            for proposal in _all_proposals(candidate)
        )
        self._session.flush()

    def load_concepts(self, sub_domain: str) -> ConceptList | None:
        found = self._session.get(CurriculumSubDomainRow, sub_domain)
        if found is None:
            return None
        rows = (
            self._session.execute(
                select(CurriculumConceptRow)
                .where(CurriculumConceptRow.sub_domain_id == sub_domain)
                .order_by(CurriculumConceptRow.concept_id)
            )
            .scalars()
            .all()
        )
        if not rows:
            return None
        return ConceptList(
            sub_domain=sub_domain,
            source=found.source,
            concepts=tuple(KnowledgeComponentId(row.concept_id) for row in rows),
        )

    def display_names(self, sub_domain: str) -> dict[str, str]:
        rows = (
            self._session.execute(
                select(CurriculumConceptRow).where(CurriculumConceptRow.sub_domain_id == sub_domain)
            )
            .scalars()
            .all()
        )
        return {row.concept_id: row.display_name for row in rows}

    def load_candidate_edges(self, sub_domain: str) -> tuple[EdgeProposal, ...]:
        return tuple(_to_proposal(row) for row in self._edges(sub_domain, kept=True))

    def load_removed_edges(self, sub_domain: str) -> tuple[RemovedEdge, ...]:
        return tuple(
            RemovedEdge(
                proposal=_to_proposal(row),
                reason=RemovalReason(row.removal_reason or RemovalReason.CONTRADICTED.value),
                detail=row.removal_detail or "",
            )
            for row in self._edges(sub_domain, kept=False)
        )

    def record_review(self, sub_domain: str, review: EdgeReview) -> None:
        statement = insert(CurriculumEdgeReviewRow).values(
            sub_domain_id=sub_domain,
            reviewer=review.reviewer,
            prerequisite_id=review.prerequisite,
            dependent_id=review.dependent,
            verdict=review.verdict.value,
            note=review.note,
            reviewed_at=review.reviewed_at,
        )
        self._session.execute(
            statement.on_conflict_do_update(
                index_elements=["sub_domain_id", "reviewer", "prerequisite_id", "dependent_id"],
                set_={
                    "verdict": statement.excluded.verdict,
                    "note": statement.excluded.note,
                    "reviewed_at": statement.excluded.reviewed_at,
                },
            )
        )
        self._session.flush()

    def load_reviews(self, sub_domain: str) -> tuple[EdgeReview, ...]:
        rows = (
            self._session.execute(
                select(CurriculumEdgeReviewRow)
                .where(CurriculumEdgeReviewRow.sub_domain_id == sub_domain)
                .order_by(
                    CurriculumEdgeReviewRow.reviewer,
                    CurriculumEdgeReviewRow.prerequisite_id,
                    CurriculumEdgeReviewRow.dependent_id,
                )
            )
            .scalars()
            .all()
        )
        return tuple(
            EdgeReview(
                reviewer=row.reviewer,
                prerequisite=KnowledgeComponentId(row.prerequisite_id),
                dependent=KnowledgeComponentId(row.dependent_id),
                verdict=Verdict(row.verdict),
                reviewed_at=row.reviewed_at,
                note=row.note,
            )
            for row in rows
        )

    def _edges(self, sub_domain: str, kept: bool) -> Sequence[CurriculumCandidateEdgeRow]:
        return (
            self._session.execute(
                select(CurriculumCandidateEdgeRow)
                .where(
                    CurriculumCandidateEdgeRow.sub_domain_id == sub_domain,
                    CurriculumCandidateEdgeRow.kept == kept,
                )
                .order_by(
                    CurriculumCandidateEdgeRow.prerequisite_id,
                    CurriculumCandidateEdgeRow.dependent_id,
                )
            )
            .scalars()
            .all()
        )


def _all_proposals(candidate: CandidateGraph) -> Iterable[EdgeProposal]:
    """Kept edges first, then the removed ones, which `kept` does not contain."""
    seen = {proposal.pair for proposal in candidate.kept}
    yield from candidate.kept
    for removed in candidate.removed:
        if removed.proposal.pair not in seen:
            yield removed.proposal


def _to_edge_row(
    sub_domain: str, proposal: EdgeProposal, removal: RemovedEdge | None
) -> CurriculumCandidateEdgeRow:
    return CurriculumCandidateEdgeRow(
        sub_domain_id=sub_domain,
        prerequisite_id=proposal.prerequisite,
        dependent_id=proposal.dependent,
        relation=proposal.relation.value,
        confidence=proposal.confidence.value,
        kept=removal is None,
        removal_reason=None if removal is None else removal.reason.value,
        removal_detail=None if removal is None else removal.detail,
        model=proposal.provenance.model,
        prompt_version=proposal.provenance.prompt_version,
        temperature=proposal.provenance.temperature,
        raw_response=proposal.provenance.raw_response,
        requested_at=proposal.provenance.requested_at,
    )


def _to_proposal(row: CurriculumCandidateEdgeRow) -> EdgeProposal:
    return EdgeProposal(
        prerequisite=KnowledgeComponentId(row.prerequisite_id),
        dependent=KnowledgeComponentId(row.dependent_id),
        relation=Relation(row.relation),
        confidence=Probability(row.confidence),
        provenance=ProposalProvenance(
            model=row.model,
            prompt_version=row.prompt_version,
            temperature=row.temperature,
            seed=None,
            requested_at=row.requested_at,
            raw_response=row.raw_response,
        ),
    )
