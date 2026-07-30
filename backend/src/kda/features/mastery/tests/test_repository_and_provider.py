from collections.abc import Iterator

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from kda.domain import KnowledgeComponentId, Probability
from kda.features.backward_tracing import Evidence
from kda.features.mastery.posterior import BktParameters
from kda.features.mastery.provider import StoredParameterMasteryProvider
from kda.features.mastery.repository import (
    FITTED,
    POOLED,
    SqlAlchemyMasteryParameterRepository,
    StoredParameters,
    pool_parameters,
)
from kda.platform.database import Base, get_engine


def parameters(prior: float, learns: float, guesses: float, slips: float) -> BktParameters:
    return BktParameters(
        prior=Probability(prior),
        learns=Probability(learns),
        guesses=Probability(guesses),
        slips=Probability(slips),
    )


def stored(name: str, source: str = FITTED, prior: float = 0.4) -> StoredParameters:
    return StoredParameters(
        component=KnowledgeComponentId(name),
        parameters=parameters(prior, 0.1, 0.2, 0.1),
        source=source,
        students=100,
        opportunities=2000,
    )


def test_pooling_averages_each_parameter() -> None:
    pooled = pool_parameters(
        {
            KnowledgeComponentId("a"): parameters(0.2, 0.1, 0.2, 0.1),
            KnowledgeComponentId("b"): parameters(0.4, 0.3, 0.4, 0.3),
        }
    )
    assert pooled.prior.value == pytest.approx(0.3)
    assert pooled.learns.value == pytest.approx(0.2)
    assert pooled.guesses.value == pytest.approx(0.3)
    assert pooled.slips.value == pytest.approx(0.2)


def test_pooling_non_degenerate_sets_cannot_produce_a_degenerate_one() -> None:
    """Each input has guess + slip < 1, so the mean does too; the model cannot invert."""
    pooled = pool_parameters(
        {
            KnowledgeComponentId("a"): parameters(0.5, 0.1, 0.60, 0.35),
            KnowledgeComponentId("b"): parameters(0.5, 0.1, 0.55, 0.40),
        }
    )
    assert not pooled.is_degenerate


def test_pooling_nothing_is_refused() -> None:
    with pytest.raises(ValueError, match="cannot pool"):
        pool_parameters({})


def test_a_component_without_parameters_falls_back_to_pooled() -> None:
    provider = StoredParameterMasteryProvider(
        stored={KnowledgeComponentId("known"): stored("known")},
        pooled=parameters(0.25, 0.1, 0.2, 0.1),
    )
    evidence = provider.mastery("s1", KnowledgeComponentId("unheard_of"))

    assert evidence.evidence is Evidence.POOLED
    assert evidence.posterior.value == pytest.approx(0.25)


def test_a_stored_pooled_row_is_reported_as_pooled() -> None:
    provider = StoredParameterMasteryProvider(
        stored={KnowledgeComponentId("thin"): stored("thin", source=POOLED)},
        pooled=parameters(0.25, 0.1, 0.2, 0.1),
    )
    assert provider.mastery("s1", KnowledgeComponentId("thin")).evidence is Evidence.POOLED


def test_a_learner_with_no_responses_keeps_the_prior() -> None:
    provider = StoredParameterMasteryProvider(
        stored={KnowledgeComponentId("a"): stored("a", prior=0.42)},
        pooled=parameters(0.25, 0.1, 0.2, 0.1),
    )
    assert provider.mastery("s1", KnowledgeComponentId("a")).posterior.value == pytest.approx(0.42)


def test_responses_move_the_posterior() -> None:
    component = KnowledgeComponentId("a")
    provider = StoredParameterMasteryProvider(
        stored={component: stored("a", prior=0.3)},
        pooled=parameters(0.25, 0.1, 0.2, 0.1),
        responses={("s1", component): [True, True, True], ("s2", component): [False, False]},
    )
    improved = provider.mastery("s1", component).posterior.value
    worsened = provider.mastery("s2", component).posterior.value

    assert improved > 0.3
    assert worsened < 0.3


@pytest.mark.requires_database
class TestPersistence:
    @pytest.fixture
    def session(self) -> Iterator[Session]:
        engine = get_engine()
        Base.metadata.create_all(engine)
        with Session(engine) as open_session:
            yield open_session
            open_session.rollback()
        with engine.begin() as connection:
            connection.execute(text("TRUNCATE bkt_parameters"))

    def test_parameters_round_trip(self, session: Session) -> None:
        repository = SqlAlchemyMasteryParameterRepository(session)
        repository.replace_all([stored("a"), stored("b", source=POOLED)])

        loaded = repository.load_all()

        assert set(loaded) == {KnowledgeComponentId("a"), KnowledgeComponentId("b")}
        assert loaded[KnowledgeComponentId("a")].source == FITTED
        assert loaded[KnowledgeComponentId("b")].source == POOLED
        assert loaded[KnowledgeComponentId("a")].parameters.prior.value == pytest.approx(0.4)

    def test_replace_all_clears_what_came_before(self, session: Session) -> None:
        repository = SqlAlchemyMasteryParameterRepository(session)
        repository.replace_all([stored("a"), stored("b")])
        repository.replace_all([stored("c")])

        assert set(repository.load_all()) == {KnowledgeComponentId("c")}

    def test_the_database_refuses_a_degenerate_parameter_set(self, session: Session) -> None:
        """The estimator rejects these; the schema is the second line of defence."""
        from sqlalchemy.exc import IntegrityError

        from kda.features.mastery.models import BktParameterRow

        session.add(
            BktParameterRow(
                component_id="bad",
                prior=0.5,
                learns=0.1,
                guesses=0.6,
                slips=0.5,
                source=FITTED,
                students=10,
                opportunities=100,
            )
        )
        with pytest.raises(IntegrityError):
            session.flush()
