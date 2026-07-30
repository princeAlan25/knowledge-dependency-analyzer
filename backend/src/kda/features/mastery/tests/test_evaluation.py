import pytest

from kda.domain import Probability
from kda.features.mastery.evaluation import (
    _auc,
    _rmse,
    predict_sequence,
    split_students,
)
from kda.features.mastery.posterior import BktParameters

PARAMETERS = BktParameters(
    prior=Probability(0.3),
    learns=Probability(0.1),
    guesses=Probability(0.2),
    slips=Probability(0.1),
)


def test_the_split_is_deterministic_for_a_seed() -> None:
    students = [f"u{i}" for i in range(100)]
    first = split_students(students, 0.2, seed=7)
    second = split_students(students, 0.2, seed=7)
    assert first == second


def test_the_split_does_not_depend_on_input_order() -> None:
    students = [f"u{i}" for i in range(100)]
    forward = split_students(students, 0.2, seed=7)
    backward = split_students(list(reversed(students)), 0.2, seed=7)
    assert forward == backward


def test_the_split_is_disjoint_and_complete() -> None:
    students = [f"u{i}" for i in range(50)]
    train, held_out = split_students(students, 0.2, seed=3)
    assert set(train).isdisjoint(held_out)
    assert set(train) | set(held_out) == set(students)
    assert len(held_out) == 10


def test_a_different_seed_gives_a_different_split() -> None:
    students = [f"u{i}" for i in range(100)]
    assert split_students(students, 0.2, seed=1) != split_students(students, 0.2, seed=2)


def test_one_prediction_per_opportunity() -> None:
    predictions = predict_sequence(PARAMETERS, [True, False, True])
    assert len(predictions) == 3
    assert all(0.0 <= value <= 1.0 for value in predictions)


def test_the_first_prediction_uses_the_prior_only() -> None:
    """Each prediction must be made before its response is seen, or the score leaks."""
    from kda.features.mastery.posterior import probability_correct

    expected = probability_correct(PARAMETERS.prior, PARAMETERS).value
    assert predict_sequence(PARAMETERS, [True])[0] == pytest.approx(expected)
    assert predict_sequence(PARAMETERS, [False])[0] == pytest.approx(expected)


def test_correct_answers_raise_later_predictions() -> None:
    predictions = predict_sequence(PARAMETERS, [True] * 5)
    assert predictions == sorted(predictions)


def test_incorrect_answers_lower_later_predictions() -> None:
    predictions = predict_sequence(PARAMETERS, [False] * 5)
    assert predictions == sorted(predictions, reverse=True)


def test_auc_is_undefined_for_a_single_class() -> None:
    assert _auc([1, 1, 1], [0.4, 0.6, 0.8]) is None
    assert _auc([0, 0], [0.1, 0.2]) is None


def test_auc_rewards_a_correct_ranking() -> None:
    assert _auc([0, 0, 1, 1], [0.1, 0.2, 0.8, 0.9]) == 1.0
    assert _auc([1, 1, 0, 0], [0.1, 0.2, 0.8, 0.9]) == 0.0


def test_rmse_is_zero_for_perfect_predictions() -> None:
    assert _rmse([1, 0, 1], [1.0, 0.0, 1.0]) == pytest.approx(0.0)


def test_rmse_penalises_confident_mistakes() -> None:
    assert _rmse([0], [1.0]) == pytest.approx(1.0)
    assert _rmse([0], [0.5]) == pytest.approx(0.5)
