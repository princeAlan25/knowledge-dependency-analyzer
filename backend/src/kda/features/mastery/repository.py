from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Protocol

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from kda.domain import KnowledgeComponentId, Probability
from kda.features.mastery.models import BktParameterRow
from kda.features.mastery.posterior import BktParameters

FITTED = "fitted"
POOLED = "pooled"


@dataclass(frozen=True, slots=True)
class StoredParameters:
    component: KnowledgeComponentId
    parameters: BktParameters
    source: str
    students: int
    opportunities: int


class MasteryParameterRepository(Protocol):
    def replace_all(self, stored: Iterable[StoredParameters]) -> None: ...

    def load_all(self) -> dict[KnowledgeComponentId, StoredParameters]: ...


class SqlAlchemyMasteryParameterRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def replace_all(self, stored: Iterable[StoredParameters]) -> None:
        self._session.execute(delete(BktParameterRow))
        self._session.flush()
        self._session.add_all(
            BktParameterRow(
                component_id=entry.component,
                prior=entry.parameters.prior.value,
                learns=entry.parameters.learns.value,
                guesses=entry.parameters.guesses.value,
                slips=entry.parameters.slips.value,
                source=entry.source,
                students=entry.students,
                opportunities=entry.opportunities,
            )
            for entry in stored
        )
        self._session.flush()

    def load_all(self) -> dict[KnowledgeComponentId, StoredParameters]:
        rows = self._session.execute(select(BktParameterRow)).scalars().all()
        return {KnowledgeComponentId(row.component_id): _to_stored(row) for row in rows}


def _to_stored(row: BktParameterRow) -> StoredParameters:
    return StoredParameters(
        component=KnowledgeComponentId(row.component_id),
        parameters=BktParameters(
            prior=Probability(row.prior),
            learns=Probability(row.learns),
            guesses=Probability(row.guesses),
            slips=Probability(row.slips),
        ),
        source=row.source,
        students=row.students,
        opportunities=row.opportunities,
    )


def pool_parameters(fitted: Mapping[KnowledgeComponentId, BktParameters]) -> BktParameters:
    """The component-wise mean of every fitted parameter set.

    Used for components the data could not support. A mean of non-degenerate parameter sets
    is itself non-degenerate, since guess + slip < 1 holds for each and the mean of values
    below a bound stays below it, so the pooled set cannot invert the model.
    """
    if not fitted:
        raise ValueError("cannot pool parameters when nothing has been fitted")

    count = len(fitted)
    totals = {"prior": 0.0, "learns": 0.0, "guesses": 0.0, "slips": 0.0}
    for parameters in fitted.values():
        totals["prior"] += parameters.prior.value
        totals["learns"] += parameters.learns.value
        totals["guesses"] += parameters.guesses.value
        totals["slips"] += parameters.slips.value

    return BktParameters(
        prior=Probability(totals["prior"] / count),
        learns=Probability(totals["learns"] / count),
        guesses=Probability(totals["guesses"] / count),
        slips=Probability(totals["slips"] / count),
    )
