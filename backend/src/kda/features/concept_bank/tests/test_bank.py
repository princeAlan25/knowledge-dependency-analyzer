from datetime import UTC, datetime

import pytest
from sqlalchemy.orm import Session

from kda.domain import KnowledgeComponentId, Probability
from kda.features.backward_tracing import Evidence
from kda.features.concept_bank import (
    ConceptBankEntry,
    SqlAlchemyConceptBankRepository,
    entries_from_session,
    seed_priors,
)
from kda.features.diagnostics import ComponentAssessment
from kda.features.knowledge_graph.models import KnowledgeComponentRow
from kda.features.mastery.posterior import BktParameters

THRESHOLD = Probability(0.95)
WHEN = datetime(2026, 8, 1, 12, 0, tzinfo=UTC)


def kc(name: str) -> KnowledgeComponentId:
    return KnowledgeComponentId(name)


def assessment(
    name: str, posterior: float, probes: int, evidence: Evidence = Evidence.FITTED
) -> ComponentAssessment:
    return ComponentAssessment(
        component=kc(name),
        prior=Probability(0.4),
        posterior=Probability(posterior),
        probes_served=probes,
        evidence=evidence,
        exhausted=False,
    )


def parameters(prior: float) -> BktParameters:
    return BktParameters(
        prior=Probability(prior),
        learns=Probability(0.12),
        guesses=Probability(0.2),
        slips=Probability(0.1),
    )


def test_only_probed_components_are_banked() -> None:
    """A component nobody was asked about carries no evidence, so banking it invents one."""
    entries = entries_from_session(
        "s1",
        [assessment("asked", 0.97, probes=3), assessment("unasked", 0.40, probes=0)],
        THRESHOLD,
        now=WHEN,
    )
    assert [e.component for e in entries] == [kc("asked")]


def test_the_mastery_verdict_follows_the_threshold() -> None:
    entries = entries_from_session(
        "s1",
        [assessment("high", 0.96, probes=2), assessment("low", 0.94, probes=2)],
        THRESHOLD,
        now=WHEN,
    )
    verdicts = {e.component: e.mastered for e in entries}
    assert verdicts[kc("high")] is True
    assert verdicts[kc("low")] is False


def test_evidence_quality_is_carried_into_the_bank() -> None:
    entries = entries_from_session(
        "s1", [assessment("a", 0.9, 2, Evidence.POOLED)], THRESHOLD, now=WHEN
    )
    assert entries[0].evidence is Evidence.POOLED


def test_seeding_replaces_only_the_prior() -> None:
    """Learn, guess and slip describe the component, not the person."""
    base = {kc("a"): parameters(0.30)}
    banked = {
        kc("a"): ConceptBankEntry(
            student_id="s1",
            component=kc("a"),
            posterior=Probability(0.88),
            mastered=False,
            probes_served=4,
            evidence=Evidence.FITTED,
            confirmed_at=WHEN,
        )
    }
    seeded = seed_priors(base, banked)

    assert seeded[kc("a")].prior.value == pytest.approx(0.88)
    assert seeded[kc("a")].learns.value == pytest.approx(0.12)
    assert seeded[kc("a")].guesses.value == pytest.approx(0.2)
    assert seeded[kc("a")].slips.value == pytest.approx(0.1)


def test_seeding_leaves_unbanked_components_untouched() -> None:
    base = {kc("a"): parameters(0.30), kc("b"): parameters(0.55)}
    seeded = seed_priors(base, {})
    assert seeded[kc("a")].prior.value == pytest.approx(0.30)
    assert seeded[kc("b")].prior.value == pytest.approx(0.55)


def test_seeding_ignores_a_banked_component_with_no_parameters() -> None:
    banked = {
        kc("ghost"): ConceptBankEntry(
            student_id="s1",
            component=kc("ghost"),
            posterior=Probability(0.9),
            mastered=False,
            probes_served=1,
            evidence=Evidence.FITTED,
            confirmed_at=WHEN,
        )
    }
    assert seed_priors({kc("a"): parameters(0.3)}, banked).keys() == {kc("a")}


@pytest.mark.requires_database
class TestPersistence:
    @pytest.fixture
    def session(self, db_session: Session) -> Session:
        """The throwaway test database. See backend/conftest.py."""
        db_session.add(KnowledgeComponentRow(id="a", topic="t", area="ar"))
        db_session.add(KnowledgeComponentRow(id="b", topic="t", area="ar"))
        db_session.flush()
        return db_session

    def entry(self, component: str, posterior: float, probes: int = 3) -> ConceptBankEntry:
        return ConceptBankEntry(
            student_id="s1",
            component=kc(component),
            posterior=Probability(posterior),
            mastered=posterior >= THRESHOLD.value,
            probes_served=probes,
            evidence=Evidence.FITTED,
            confirmed_at=WHEN,
        )

    def test_entries_round_trip(self, session: Session) -> None:
        repository = SqlAlchemyConceptBankRepository(session)
        repository.upsert_all([self.entry("a", 0.97), self.entry("b", 0.42)])

        banked = repository.for_student("s1")

        assert set(banked) == {kc("a"), kc("b")}
        assert banked[kc("a")].mastered is True
        assert banked[kc("b")].mastered is False
        assert banked[kc("a")].posterior.value == pytest.approx(0.97)

    def test_a_later_sessions_verdict_supersedes_an_earlier_one(self, session: Session) -> None:
        repository = SqlAlchemyConceptBankRepository(session)
        repository.upsert_all([self.entry("a", 0.40, probes=2)])
        repository.upsert_all([self.entry("a", 0.96, probes=5)])

        banked = repository.for_student("s1")

        assert len(banked) == 1
        assert banked[kc("a")].posterior.value == pytest.approx(0.96)

    def test_probes_served_accumulates_across_sessions(self, session: Session) -> None:
        """The verdict is replaced; the count of opportunities consumed is not.

        `probes_served` is the offset `ReplayProbeSource` starts from, so replacing it lets a
        third session re-serve the attempts the second one already used. The posterior stays
        arithmetically correct while its inputs stop being independent, which is precisely the
        double-counting the offset was introduced to prevent — fixed for the first return and
        silently broken for every one after it.
        """
        repository = SqlAlchemyConceptBankRepository(session)
        repository.upsert_all([self.entry("a", 0.40, probes=2)])
        repository.upsert_all([self.entry("a", 0.96, probes=5)])
        repository.upsert_all([self.entry("a", 0.98, probes=3)])

        assert repository.for_student("s1")[kc("a")].probes_served == 10

    def test_a_first_session_records_only_what_it_served(self, session: Session) -> None:
        repository = SqlAlchemyConceptBankRepository(session)
        repository.upsert_all([self.entry("a", 0.40, probes=4)])

        assert repository.for_student("s1")[kc("a")].probes_served == 4

    def test_accumulation_is_per_component(self, session: Session) -> None:
        repository = SqlAlchemyConceptBankRepository(session)
        repository.upsert_all([self.entry("a", 0.4, probes=2), self.entry("b", 0.4, probes=7)])
        repository.upsert_all([self.entry("a", 0.9, probes=3)])

        banked = repository.for_student("s1")

        assert banked[kc("a")].probes_served == 5
        assert banked[kc("b")].probes_served == 7

    def test_one_learner_cannot_read_another(self, session: Session) -> None:
        repository = SqlAlchemyConceptBankRepository(session)
        repository.upsert_all([self.entry("a", 0.97)])

        assert repository.for_student("someone_else") == {}

    def test_banking_nothing_is_harmless(self, session: Session) -> None:
        SqlAlchemyConceptBankRepository(session).upsert_all([])
        assert SqlAlchemyConceptBankRepository(session).for_student("s1") == {}
