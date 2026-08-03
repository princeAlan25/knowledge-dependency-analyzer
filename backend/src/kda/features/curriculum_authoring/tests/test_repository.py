from datetime import UTC, datetime

import pytest
from sqlalchemy.orm import Session

from kda.domain import KnowledgeComponentId, Probability
from kda.features.curriculum_authoring.proposals import (
    ConceptList,
    EdgeProposal,
    ProposalProvenance,
    ProposalSet,
    Relation,
)
from kda.features.curriculum_authoring.refinement import RemovalReason, refine
from kda.features.curriculum_authoring.repository import SqlAlchemyCurriculumRepository
from kda.features.curriculum_authoring.review import EdgeReview, Verdict

pytestmark = pytest.mark.requires_database

WHEN = datetime(2026, 8, 2, tzinfo=UTC)
PROVENANCE = ProposalProvenance(
    model="synthetic-example",
    prompt_version="v1",
    temperature=0.0,
    seed=None,
    requested_at=WHEN,
    raw_response='{"relation": "prerequisite"}',
)
NAMES = {"a": "concept A", "b": "concept B", "c": "concept C"}


def kc(name: str) -> KnowledgeComponentId:
    return KnowledgeComponentId(name)


def proposal(prerequisite: str, dependent: str, confidence: float = 0.8) -> EdgeProposal:
    return EdgeProposal(
        prerequisite=kc(prerequisite),
        dependent=kc(dependent),
        relation=Relation.PREREQUISITE,
        confidence=Probability(confidence),
        provenance=PROVENANCE,
    )


def candidate_of(*proposals: EdgeProposal) -> object:
    concepts = ConceptList(
        sub_domain="fractions",
        source="a syllabus section, for tests only",
        concepts=(kc("a"), kc("b"), kc("c")),
    )
    return refine(ProposalSet(concepts, proposals))


@pytest.fixture
def session(db_session: Session) -> Session:
    """The throwaway test database, never the working one. See backend/conftest.py."""
    return db_session


def review(reviewer: str, verdict: Verdict, note: str = "") -> EdgeReview:
    return EdgeReview(
        reviewer=reviewer,
        prerequisite=kc("a"),
        dependent=kc("b"),
        verdict=verdict,
        reviewed_at=WHEN,
        note=note,
    )


def test_a_candidate_round_trips(session: Session) -> None:
    repository = SqlAlchemyCurriculumRepository(session)
    repository.store_candidate(candidate_of(proposal("a", "b"), proposal("b", "c")), NAMES)  # type: ignore[arg-type]

    concepts = repository.load_concepts("fractions")

    assert concepts is not None
    assert len(concepts) == 3
    assert concepts.source == "a syllabus section, for tests only"
    assert len(repository.load_candidate_edges("fractions")) == 2


def test_provenance_survives_the_round_trip(session: Session) -> None:
    """Without it a stored proposal could not be judged or audited."""
    repository = SqlAlchemyCurriculumRepository(session)
    repository.store_candidate(candidate_of(proposal("a", "b")), NAMES)  # type: ignore[arg-type]

    edge = repository.load_candidate_edges("fractions")[0]

    assert edge.provenance.model == "synthetic-example"
    assert edge.provenance.raw_response == '{"relation": "prerequisite"}'
    assert edge.confidence.value == pytest.approx(0.8)


def test_display_names_are_kept_for_the_reviewer(session: Session) -> None:
    repository = SqlAlchemyCurriculumRepository(session)
    repository.store_candidate(candidate_of(proposal("a", "b")), NAMES)  # type: ignore[arg-type]

    assert repository.display_names("fractions")["a"] == "concept A"


def test_removed_edges_are_stored_rather_than_discarded(session: Session) -> None:
    """The lecturer judges what the model proposed, so what was cut stays visible."""
    repository = SqlAlchemyCurriculumRepository(session)
    repository.store_candidate(
        candidate_of(  # type: ignore[arg-type]
            proposal("a", "b", confidence=0.9),
            proposal("b", "c", confidence=0.8),
            proposal("c", "a", confidence=0.2),
        ),
        NAMES,
    )

    removed = repository.load_removed_edges("fractions")

    assert len(removed) == 1
    assert removed[0].reason is RemovalReason.CYCLE_BROKEN
    assert removed[0].proposal.confidence.value == pytest.approx(0.2)


def test_an_unimported_sub_domain_reads_as_absent(session: Session) -> None:
    assert SqlAlchemyCurriculumRepository(session).load_concepts("never_imported") is None


def test_a_verdict_round_trips(session: Session) -> None:
    repository = SqlAlchemyCurriculumRepository(session)
    repository.store_candidate(candidate_of(proposal("a", "b")), NAMES)  # type: ignore[arg-type]
    repository.record_review("fractions", review("dr_uwase", Verdict.ACCEPT, "clearly holds"))

    stored = repository.load_reviews("fractions")

    assert len(stored) == 1
    assert stored[0].verdict is Verdict.ACCEPT
    assert stored[0].note == "clearly holds"


def test_a_reviewer_changing_their_mind_leaves_one_verdict(session: Session) -> None:
    repository = SqlAlchemyCurriculumRepository(session)
    repository.store_candidate(candidate_of(proposal("a", "b")), NAMES)  # type: ignore[arg-type]
    repository.record_review("fractions", review("dr_uwase", Verdict.ACCEPT))
    repository.record_review("fractions", review("dr_uwase", Verdict.REVERSE))

    stored = repository.load_reviews("fractions")

    assert len(stored) == 1
    assert stored[0].verdict is Verdict.REVERSE


def test_two_reviewers_on_one_edge_leave_two_verdicts(session: Session) -> None:
    """Inter-rater agreement has nothing to compare if one overwrites the other."""
    repository = SqlAlchemyCurriculumRepository(session)
    repository.store_candidate(candidate_of(proposal("a", "b")), NAMES)  # type: ignore[arg-type]
    repository.record_review("fractions", review("dr_uwase", Verdict.ACCEPT))
    repository.record_review("fractions", review("mr_habimana", Verdict.REJECT))

    assert len(repository.load_reviews("fractions")) == 2


def test_re_importing_replaces_the_candidate_but_keeps_verdicts(session: Session) -> None:
    """A verdict is about an edge, not about the import that happened to carry it."""
    repository = SqlAlchemyCurriculumRepository(session)
    repository.store_candidate(candidate_of(proposal("a", "b"), proposal("b", "c")), NAMES)  # type: ignore[arg-type]
    repository.record_review("fractions", review("dr_uwase", Verdict.ACCEPT))

    repository.store_candidate(candidate_of(proposal("a", "b")), NAMES)  # type: ignore[arg-type]

    assert len(repository.load_candidate_edges("fractions")) == 1
    assert len(repository.load_reviews("fractions")) == 1
