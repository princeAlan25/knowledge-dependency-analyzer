"""Fitted BKT parameters, sourced behind a protocol so nothing downstream imports pyBKT."""

from collections.abc import Mapping
from typing import Protocol

import pandas as pd
import structlog

from kda.domain import KnowledgeComponentId, Probability
from kda.features.mastery.attempts import (
    DEFAULT_MINIMUM_STUDENTS,
    AttemptLog,
)
from kda.features.mastery.backend import verify_mastery_backend
from kda.features.mastery.errors import (
    DegenerateFitError,
    UnknownKnowledgeComponentError,
)
from kda.features.mastery.posterior import BktParameters
from kda.features.mastery.problem_log import (
    CORRECT_COLUMN,
    EXERCISE_COLUMN,
    TIME_COLUMN,
    USER_COLUMN,
)

logger = structlog.get_logger(__name__)

# pyBKT names the columns it wants; this maps them onto the reduced log's names.
_PYBKT_COLUMNS = {
    "user_id": USER_COLUMN,
    "skill_name": EXERCISE_COLUMN,
    "correct": CORRECT_COLUMN,
    "order_id": TIME_COLUMN,
}

_PARAMETER_NAMES = ("prior", "learns", "guesses", "slips")


class MasteryEstimator(Protocol):
    """A source of fitted parameters for a knowledge component.

    Deliberately narrow. Applying the parameters to a learner's responses is
    `kda.features.mastery.posterior`, which needs no model object, so the backward tracer
    can update a posterior probe by probe without pyBKT in the process.
    """

    def parameters_for(self, component: KnowledgeComponentId) -> BktParameters: ...

    def can_estimate(self, component: KnowledgeComponentId) -> bool: ...


class FittedParameters:
    """An estimator backed by parameters already fitted, for tests and for serving."""

    def __init__(self, parameters: Mapping[KnowledgeComponentId, BktParameters]) -> None:
        self._parameters = dict(parameters)

    def parameters_for(self, component: KnowledgeComponentId) -> BktParameters:
        found = self._parameters.get(component)
        if found is None:
            raise UnknownKnowledgeComponentError(component)
        return found

    def can_estimate(self, component: KnowledgeComponentId) -> bool:
        return component in self._parameters

    def components(self) -> tuple[KnowledgeComponentId, ...]:
        return tuple(sorted(self._parameters))


def fit_component(
    log: AttemptLog,
    component: KnowledgeComponentId,
    seed: int,
    num_fits: int = 5,
    minimum_students: int = DEFAULT_MINIMUM_STUDENTS,
    observations: pd.DataFrame | None = None,
) -> BktParameters:
    """Fit one component, refusing thin data and rejecting a degenerate result.

    Raises InsufficientOpportunitiesError before fitting, and DegenerateFitError after, so a
    caller never receives parameters that look usable but are not.

    `observations` overrides the rows used, which is how held-out evaluation fits on training
    learners only. The floor is still checked against the full log, since it describes
    whether the component is fittable at all rather than whether one split is large enough.
    """
    verify_mastery_backend()
    from pyBKT.models import Model

    rows = log.observations(component, minimum_students=minimum_students)
    if observations is not None:
        rows = observations

    model = Model(seed=seed, num_fits=num_fits)
    model.fit(data=rows, defaults=_PYBKT_COLUMNS)
    values = _extract(model, component)

    parameters = BktParameters(
        prior=Probability(values["prior"]),
        learns=Probability(values["learns"]),
        guesses=Probability(values["guesses"]),
        slips=Probability(values["slips"]),
    )
    if parameters.is_degenerate:
        raise DegenerateFitError(
            component=component,
            guesses=parameters.guesses.value,
            slips=parameters.slips.value,
        )

    coverage = log.coverage(component)
    logger.info(
        "component_fitted",
        component=component,
        students=coverage.students,
        qualifying_students=coverage.qualifying_students,
        opportunities=coverage.opportunities,
        prior=parameters.prior.value,
        learns=parameters.learns.value,
        guesses=parameters.guesses.value,
        slips=parameters.slips.value,
    )
    return parameters


def _extract(model: object, component: KnowledgeComponentId) -> dict[str, float]:
    frame = model.params()  # type: ignore[attr-defined]
    values: dict[str, float] = {}
    for name in _PARAMETER_NAMES:
        values[name] = float(frame.loc[(component, name, "default"), "value"])
    return values
