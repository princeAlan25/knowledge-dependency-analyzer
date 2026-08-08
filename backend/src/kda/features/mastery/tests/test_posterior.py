from itertools import permutations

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


# The smallest rates across this system's 527 fitted components, measured from the study 1
# artifact. The property below is asserted only within the band real fits occupy, because it is
# an empirical observation about that band and not a theorem: hypothesis has broken it twice
# outside it, at rates an order of magnitude smaller than anything pyBKT has produced here.
OBSERVED_MINIMUM_GUESS = 0.0059
OBSERVED_MINIMUM_SLIP = 0.0081
OBSERVED_MINIMUM_LEARNS = 0.004


@st.composite
def fitted_parameter_sets(draw: st.DrawFn) -> BktParameters:
    """Parameter sets inside the band this system's own fits occupy.

    Not a cosmetic restriction. As any rate approaches zero an answer becomes conclusive, an
    answer contradicting the current belief becomes impossible under the model, and the
    `evidence == 0` guard freezes the posterior rather than moving it. Sequences stop behaving
    monotonically and the property below genuinely fails.
    """
    guesses = draw(st.floats(min_value=OBSERVED_MINIMUM_GUESS, max_value=0.85))
    slips = draw(
        st.floats(min_value=OBSERVED_MINIMUM_SLIP, max_value=max(OBSERVED_MINIMUM_SLIP, 0.34))
    )
    assume(guesses + slips < 1.0)
    return BktParameters(
        prior=Probability(draw(st.floats(min_value=0.005, max_value=0.99))),
        learns=Probability(draw(st.floats(min_value=OBSERVED_MINIMUM_LEARNS, max_value=0.86))),
        guesses=Probability(guesses),
        slips=Probability(slips),
    )


@settings(max_examples=120)
@given(parameters=fitted_parameter_sets(), correct=st.integers(0, 4), wrong=st.integers(0, 4))
def test_bunched_orderings_bracket_the_rest_within_the_fitted_band(
    parameters: BktParameters, correct: int, wrong: int
) -> None:
    """Within the band real fits occupy, the two bunched orderings bound every interleaving.

    The learning transition is applied after every observation, so later evidence weighs more
    than earlier, and bunching the successes at one end or the other pushes the result furthest.

    This is what lets a mark - which records how many answers were right and never the order -
    be reported as two orderings at the cost of two traces rather than one per permutation. A
    bare mark is otherwise deceptively lossy: on this system's real fitted parameters a score of
    3 out of 8 is consistent with a posterior anywhere from 0.12 to 0.94.

    Three things are deliberately not claimed.

    Which of the pair is the lower. Ordinarily correct-first, but the order reverses as guess
    and slip approach zero.

    That the property holds for every parameter set. It does not, and hypothesis found the
    counterexample both times an earlier version claimed it - which is why the strategy is
    pinned to the measured band above rather than to the unit interval.

    That these are therefore true bounds. They are two concrete orderings whose disagreement is
    a lower bound on the ambiguity, which is the safe direction: the interface may understate
    how little a mark settles, never overstate it. That is why it says "if every right answer
    came first" and "if every right answer came last" rather than "the range".
    """
    assume(correct + wrong > 0)
    outcomes = [True] * correct + [False] * wrong

    bunched = [
        trace(parameters, outcomes).value,
        trace(parameters, list(reversed(outcomes))).value,
    ]
    lowest, highest = min(bunched), max(bunched)

    for ordering in set(permutations(outcomes)):
        final = trace(parameters, ordering).value
        assert lowest - 1e-9 <= final <= highest + 1e-9
