from typing import NamedTuple

import numpy as np
import pandas as pd
import pytest
from pyBKT.models import Model

# A BKT fit that silently produces NaN priors and bound-pinned parameters looks like a
# working fit from the outside. This test simulates learners from known parameters and
# asserts the estimator recovers them, so a broken build fails here rather than in a
# result that reaches the thesis.

pytestmark = pytest.mark.requires_working_pybkt

SEED = 20260801
STUDENTS = 500
OPPORTUNITIES = 30
TRUE_PRIOR = 0.20
TRUE_LEARNS = 0.15
TRUE_SLIPS = 0.10
TRUE_GUESSES = 0.20
SKILL = "synthetic_kc"

COLUMNS = {
    "user_id": "user_id",
    "skill_name": "skill_name",
    "correct": "correct",
    "order_id": "order_id",
}


class FittedModel(NamedTuple):
    model: Model
    data: pd.DataFrame

    def parameter(self, name: str) -> float:
        return float(self.model.params().loc[(SKILL, name, "default"), "value"])


def simulate_bkt_responses() -> pd.DataFrame:
    rng = np.random.default_rng(SEED)
    rows = []
    order = 0
    for student in range(STUDENTS):
        mastered = bool(rng.random() < TRUE_PRIOR)
        for _ in range(OPPORTUNITIES):
            correct = rng.random() > TRUE_SLIPS if mastered else rng.random() < TRUE_GUESSES
            rows.append(
                {
                    "user_id": f"s{student:04d}",
                    "skill_name": SKILL,
                    "correct": int(correct),
                    "order_id": order,
                }
            )
            order += 1
            if not mastered and rng.random() < TRUE_LEARNS:
                mastered = True
    return pd.DataFrame(rows)


@pytest.fixture(scope="module")
def fitted() -> FittedModel:
    data = simulate_bkt_responses()
    model = Model(seed=SEED, num_fits=5)
    model.fit(data=data, defaults=COLUMNS)
    return FittedModel(model=model, data=data)


def test_fitted_parameters_are_finite(fitted: FittedModel) -> None:
    for name in ("prior", "learns", "guesses", "slips"):
        assert np.isfinite(fitted.parameter(name)), f"{name} is not finite"


def test_fitted_parameters_are_not_pinned_at_their_bounds(fitted: FittedModel) -> None:
    for name in ("prior", "learns", "guesses", "slips"):
        value = fitted.parameter(name)
        assert 0.001 < value < 0.999, f"{name}={value} sits at a bound"


def test_predictions_contain_no_missing_values(fitted: FittedModel) -> None:
    predictions = fitted.model.predict(data=fitted.data)
    assert int(predictions["correct_predictions"].isna().sum()) == 0
    assert int(predictions["state_predictions"].isna().sum()) == 0


def test_recovers_generating_parameters(fitted: FittedModel) -> None:
    truth = {
        "prior": TRUE_PRIOR,
        "learns": TRUE_LEARNS,
        "guesses": TRUE_GUESSES,
        "slips": TRUE_SLIPS,
    }
    # BKT parameters are only weakly identifiable, so the band is wide on purpose; it is
    # here to catch a broken estimator, not to certify estimation quality.
    for name, expected in truth.items():
        actual = fitted.parameter(name)
        assert abs(actual - expected) < 0.15, f"{name}={actual:.4f} expected near {expected}"


def test_predicts_better_than_chance(fitted: FittedModel) -> None:
    assert fitted.model.evaluate(data=fitted.data, metric="auc") > 0.6
