import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from kda.domain import InvalidProbabilityError, Probability
from kda.features.mastery.posterior import (
    BktParameters,
    apply_learning,
    condition_on_response,
    observe,
    probability_correct,
    trace,
)

probabilities = st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False)


@st.composite
def parameter_sets(draw: st.DrawFn) -> BktParameters:
    return BktParameters(
        prior=Probability(draw(probabilities)),
        learns=Probability(draw(probabilities)),
        guesses=Probability(draw(probabilities)),
        slips=Probability(draw(probabilities)),
    )


@st.composite
def usable_parameter_sets(draw: st.DrawFn) -> BktParameters:
    """Non-degenerate: a correct answer is evidence for mastery, not against it."""
    parameters = draw(parameter_sets())
    assume(not parameters.is_degenerate)
    return parameters


def test_a_probability_rejects_values_outside_the_unit_interval() -> None:
    for value in (-0.0001, 1.0001, float("nan")):
        with pytest.raises(InvalidProbabilityError):
            Probability(value)


@given(parameter_sets(), probabilities, st.booleans())
@settings(max_examples=500)
def test_the_posterior_stays_a_probability(
    parameters: BktParameters, start: float, correct: bool
) -> None:
    """The invariant that matters: no parameter set can produce a NaN or out-of-range value."""
    result = observe(Probability(start), parameters, correct)
    assert 0.0 <= result.value <= 1.0


@given(usable_parameter_sets(), probabilities)
@settings(max_examples=500)
def test_a_correct_response_never_decreases_the_posterior(
    parameters: BktParameters, start: float
) -> None:
    before = Probability(start)
    after = condition_on_response(before, parameters, correct=True)
    assert after.value >= before.value - 1e-12


@given(usable_parameter_sets(), probabilities)
@settings(max_examples=500)
def test_an_incorrect_response_never_increases_the_posterior(
    parameters: BktParameters, start: float
) -> None:
    before = Probability(start)
    after = condition_on_response(before, parameters, correct=False)
    assert after.value <= before.value + 1e-12


@given(parameter_sets(), probabilities)
@settings(max_examples=300)
def test_learning_never_reduces_mastery(parameters: BktParameters, start: float) -> None:
    before = Probability(start)
    assert apply_learning(before, parameters).value >= before.value - 1e-12


@given(parameter_sets(), probabilities)
@settings(max_examples=300)
def test_predicted_correctness_is_a_probability(parameters: BktParameters, start: float) -> None:
    assert 0.0 <= probability_correct(Probability(start), parameters).value <= 1.0


@given(usable_parameter_sets(), st.lists(st.booleans(), max_size=40))
@settings(max_examples=300)
def test_a_trace_of_any_length_stays_a_probability(
    parameters: BktParameters, responses: list[bool]
) -> None:
    assert 0.0 <= trace(parameters, responses).value <= 1.0


@given(usable_parameter_sets(), st.integers(min_value=1, max_value=25))
@settings(max_examples=200)
def test_consecutive_correct_answers_are_monotone(parameters: BktParameters, count: int) -> None:
    posterior = parameters.prior
    for _ in range(count):
        updated = observe(posterior, parameters, correct=True)
        assert updated.value >= posterior.value - 1e-12
        posterior = updated


def test_certainty_of_mastery_survives_a_correct_answer() -> None:
    parameters = BktParameters(
        prior=Probability(1.0),
        learns=Probability(0.1),
        guesses=Probability(0.2),
        slips=Probability(0.1),
    )
    assert observe(Probability(1.0), parameters, correct=True).value == 1.0


def test_a_slip_free_model_rules_out_mastery_after_an_error() -> None:
    """With slip = 0 a master never answers wrongly, so one error is conclusive."""
    parameters = BktParameters(
        prior=Probability(0.9),
        learns=Probability(0.0),
        guesses=Probability(0.2),
        slips=Probability(0.0),
    )
    assert condition_on_response(Probability(0.9), parameters, correct=False).value == 0.0


def test_degeneracy_is_detected() -> None:
    inverted = BktParameters(
        prior=Probability(0.3),
        learns=Probability(0.1),
        guesses=Probability(0.6),
        slips=Probability(0.5),
    )
    assert inverted.is_degenerate

    ordinary = BktParameters(
        prior=Probability(0.3),
        learns=Probability(0.1),
        guesses=Probability(0.2),
        slips=Probability(0.1),
    )
    assert not ordinary.is_degenerate


def test_an_impossible_observation_leaves_the_posterior_untouched() -> None:
    """guess = 0 and no mastery makes a correct answer impossible; 0/0 must not become NaN."""
    parameters = BktParameters(
        prior=Probability(0.0),
        learns=Probability(0.0),
        guesses=Probability(0.0),
        slips=Probability(0.0),
    )
    assert condition_on_response(Probability(0.0), parameters, correct=True).value == 0.0
