"""The Bayesian Knowledge Tracing filter: parameters, the update rule, and prediction.

Fitting the four parameters is pyBKT's job. Applying them to a response is a closed-form
step, implemented here so that the backward tracer can update a posterior probe by probe
without holding a fitted model, and so the invariants below can be property-tested without
fitting anything.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from kda.domain import Probability


@dataclass(frozen=True, slots=True)
class BktParameters:
    """The four Corbett and Anderson parameters for one knowledge component."""

    prior: Probability
    learns: Probability
    guesses: Probability
    slips: Probability

    @property
    def is_degenerate(self) -> bool:
        """True when a correct answer is evidence *against* mastery.

        BKT is only interpretable while guess + slip < 1. Past that the model inverts: an
        unmastered guesser is likelier to answer correctly than a master is, so the
        posterior moves the wrong way and "mastery" stops meaning mastery. Baker, Corbett
        and Aleven (2008) call this model degeneracy; a fit landing here is reported rather
        than used.
        """
        return self.guesses.value + self.slips.value >= 1.0

    @property
    def discriminability(self) -> Probability:
        """P(correct | mastered) minus P(correct | not mastered): what one probe is worth.

        A component fitted with a high guess rate is one an unmastered learner answers
        correctly nearly as often as a master does, so each response barely moves the
        posterior and no number of probes settles the question. This states that directly, as
        (1 - slip) - guess. It reaches 0 exactly when the fit becomes degenerate, so it and
        `is_degenerate` are two readings of the same quantity.

        Study 2 measured the consequence — see ADR-0008. The tracer reports it alongside every
        verdict so a halt resting on parameters that cannot support it says so.
        """
        difference = (1.0 - self.slips.value) - self.guesses.value
        return Probability(max(0.0, difference))

    def render(self) -> str:
        return (
            f"prior={self.prior} learns={self.learns} " f"guesses={self.guesses} slips={self.slips}"
        )


def condition_on_response(
    posterior: Probability, parameters: BktParameters, correct: bool
) -> Probability:
    """Bayes' rule for one observation, before the learning transition."""
    mastered = posterior.value
    unmastered = 1.0 - mastered

    if correct:
        numerator = mastered * (1.0 - parameters.slips.value)
        evidence = numerator + unmastered * parameters.guesses.value
    else:
        numerator = mastered * parameters.slips.value
        evidence = numerator + unmastered * (1.0 - parameters.guesses.value)

    # Degenerate parameter sets can make an observation impossible under the model, leaving
    # 0/0. Such a response carries no information, so the posterior is left where it was
    # rather than becoming NaN.
    if evidence == 0.0:
        return posterior
    return Probability(numerator / evidence)


def apply_learning(posterior: Probability, parameters: BktParameters) -> Probability:
    """The chance of having learnt the component since the last opportunity."""
    mastered = posterior.value
    return Probability(mastered + (1.0 - mastered) * parameters.learns.value)


def observe(posterior: Probability, parameters: BktParameters, correct: bool) -> Probability:
    """One full BKT step: condition on the response, then allow for learning."""
    return apply_learning(condition_on_response(posterior, parameters, correct), parameters)


def trace(
    parameters: BktParameters,
    responses: Iterable[bool],
    initial: Probability | None = None,
) -> Probability:
    """Posterior mastery after a sequence of responses, starting from P(L0)."""
    posterior = initial if initial is not None else parameters.prior
    for correct in responses:
        posterior = observe(posterior, parameters, correct)
    return posterior


def probability_correct(posterior: Probability, parameters: BktParameters) -> Probability:
    """P(correct on the next opportunity), which is what predictive accuracy scores."""
    mastered = posterior.value
    return Probability(
        mastered * (1.0 - parameters.slips.value) + (1.0 - mastered) * parameters.guesses.value
    )
