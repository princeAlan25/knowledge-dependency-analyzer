"""Held-out predictive accuracy for the BKT estimator.

Learners are split, not rows. Predicting a held-out *opportunity* for a learner whose other
opportunities were used to fit leaks information and inflates the score; predicting for a
learner the fit never saw is the honest question, and it is the one the deployed system
faces.

Every prediction comes from `posterior`, the same filter the backward tracer will use, so
what is scored here is what will run in production rather than pyBKT's own predict path.
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import structlog
from sklearn.metrics import roc_auc_score

from kda.domain import KnowledgeComponentId
from kda.features.mastery.attempts import DEFAULT_MINIMUM_STUDENTS, AttemptLog
from kda.features.mastery.errors import MasteryError
from kda.features.mastery.estimator import fit_component
from kda.features.mastery.posterior import BktParameters, observe, probability_correct
from kda.features.mastery.problem_log import CORRECT_COLUMN, USER_COLUMN

logger = structlog.get_logger(__name__)

DEFAULT_HELDOUT_FRACTION = 0.2


@dataclass(frozen=True, slots=True)
class ComponentScore:
    component: KnowledgeComponentId
    train_students: int
    test_students: int
    predictions: int
    auc: float | None
    rmse: float
    parameters: BktParameters


@dataclass(frozen=True, slots=True)
class Predictions:
    predicted: tuple[float, ...]
    actual: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class EvaluationResult:
    components_scored: int
    components_skipped: int
    predictions: int
    pooled_auc: float
    weighted_component_auc: float
    mean_component_auc: float
    median_component_auc: float
    rmse: float
    per_component: tuple[ComponentScore, ...]

    def render(self) -> str:
        return (
            f"components={self.components_scored} (skipped {self.components_skipped}) "
            f"predictions={self.predictions:,} "
            f"within-component AUC={self.weighted_component_auc:.4f} "
            f"pooled AUC={self.pooled_auc:.4f} RMSE={self.rmse:.4f}"
        )


def split_students(
    students: Sequence[str], heldout_fraction: float, seed: int
) -> tuple[list[str], list[str]]:
    """Deterministic split. Sorted first so the result cannot depend on frame order."""
    ordered = sorted(set(students))
    generator = np.random.default_rng(seed)
    shuffled = [str(name) for name in generator.permutation(np.array(ordered, dtype=object))]
    cut = int(round(len(shuffled) * heldout_fraction))
    return shuffled[cut:], shuffled[:cut]


def predict_sequence(parameters: BktParameters, responses: Sequence[bool]) -> list[float]:
    """One prediction per opportunity, each made before that response is seen."""
    posterior = parameters.prior
    predictions: list[float] = []
    for correct in responses:
        predictions.append(probability_correct(posterior, parameters).value)
        posterior = observe(posterior, parameters, correct)
    return predictions


def score_component(
    log: AttemptLog,
    component: KnowledgeComponentId,
    seed: int,
    heldout_fraction: float = DEFAULT_HELDOUT_FRACTION,
    minimum_students: int = DEFAULT_MINIMUM_STUDENTS,
    num_fits: int = 5,
) -> tuple[ComponentScore, Predictions]:
    """Fit on the training learners, then predict every held-out learner's sequence."""
    observations = log.observations(component, minimum_students=minimum_students)
    train_students, test_students = split_students(
        observations[USER_COLUMN].tolist(), heldout_fraction, seed
    )
    if not train_students or not test_students:
        raise MasteryError(f"{component!r} has too few learners to hold any out")

    parameters = fit_component(
        log,
        component,
        seed=seed,
        num_fits=num_fits,
        minimum_students=minimum_students,
        observations=observations[observations[USER_COLUMN].isin(train_students)],
    )

    held_out = observations[observations[USER_COLUMN].isin(test_students)]
    predicted: list[float] = []
    actual: list[int] = []
    for _student, rows in held_out.groupby(USER_COLUMN, sort=True):
        responses = [bool(value) for value in rows[CORRECT_COLUMN]]
        predicted.extend(predict_sequence(parameters, responses))
        actual.extend(int(value) for value in rows[CORRECT_COLUMN])

    score = ComponentScore(
        component=component,
        train_students=len(train_students),
        test_students=len(test_students),
        predictions=len(predicted),
        auc=_auc(actual, predicted),
        rmse=_rmse(actual, predicted),
        parameters=parameters,
    )
    return score, Predictions(predicted=tuple(predicted), actual=tuple(actual))


def evaluate(
    log: AttemptLog,
    seed: int,
    components: Sequence[KnowledgeComponentId] | None = None,
    heldout_fraction: float = DEFAULT_HELDOUT_FRACTION,
    minimum_students: int = DEFAULT_MINIMUM_STUDENTS,
    num_fits: int = 5,
) -> EvaluationResult:
    """Score every fittable component once, pooling predictions into a single figure."""
    targets = components if components is not None else log.fittable(minimum_students)

    scores: list[ComponentScore] = []
    pooled_predicted: list[float] = []
    pooled_actual: list[int] = []
    skipped = 0

    for index, component in enumerate(targets, start=1):
        try:
            score, predictions = score_component(
                log,
                component,
                seed=seed,
                heldout_fraction=heldout_fraction,
                minimum_students=minimum_students,
                num_fits=num_fits,
            )
        except MasteryError as error:
            skipped += 1
            logger.warning(
                "component_skipped",
                component=component,
                reason=type(error).__name__,
                detail=str(error),
            )
            continue

        scores.append(score)
        pooled_predicted.extend(predictions.predicted)
        pooled_actual.extend(predictions.actual)

        if index % 25 == 0:
            logger.info(
                "evaluation_progress",
                seen=index,
                of=len(targets),
                scored=len(scores),
                skipped=skipped,
            )

    pooled = _auc(pooled_actual, pooled_predicted)
    return EvaluationResult(
        components_scored=len(scores),
        components_skipped=skipped,
        predictions=len(pooled_predicted),
        pooled_auc=pooled if pooled is not None else float("nan"),
        weighted_component_auc=_aggregate_component_auc(scores, weighted=True),
        mean_component_auc=_aggregate_component_auc(scores, weighted=False),
        median_component_auc=_median_component_auc(scores),
        rmse=_rmse(pooled_actual, pooled_predicted),
        per_component=tuple(scores),
    )


def _aggregate_component_auc(scores: Sequence[ComponentScore], weighted: bool) -> float:
    """Discrimination *within* components, which is the quantity BKT is supposed to have.

    Pooling every prediction into one AUC also rewards telling components apart: base rates
    across the graph span roughly 0.02 to 0.98, so a model that only knew each component's
    difficulty would score well above chance on the pooled set without saying anything about
    any individual learner. Averaging the per-component figures removes that.
    """
    defined = [score for score in scores if score.auc is not None]
    if not defined:
        return float("nan")
    values = np.array([score.auc for score in defined], dtype=float)
    if not weighted:
        return float(values.mean())
    weights = np.array([score.predictions for score in defined], dtype=float)
    if weights.sum() == 0:
        return float("nan")
    return float(np.average(values, weights=weights))


def _median_component_auc(scores: Sequence[ComponentScore]) -> float:
    defined = [score.auc for score in scores if score.auc is not None]
    if not defined:
        return float("nan")
    return float(np.median(np.array(defined, dtype=float)))


def _auc(actual: Sequence[int], predicted: Sequence[float]) -> float | None:
    """None when every held-out response carries the same label, where AUC is undefined."""
    if len(set(actual)) < 2:
        return None
    return float(roc_auc_score(np.array(actual), np.array(predicted)))


def _rmse(actual: Sequence[int], predicted: Sequence[float]) -> float:
    if not actual:
        return float("nan")
    difference = np.array(predicted, dtype=float) - np.array(actual, dtype=float)
    return float(np.sqrt(np.mean(difference**2)))
