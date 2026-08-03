"""Agreement statistics over an expert review.

Two different questions get asked of the same review data, and conflating them would be the
easiest way to overstate the result:

  - **Model-expert agreement** asks how often the expert accepted what the model proposed.
    With one lecturer this is the whole quantitative result, and it is the number the thesis
    claim rests on.
  - **Inter-rater agreement** asks how often two experts agreed with each other. It needs two
    reviewers and says nothing about the model; it is the check on whether the task is
    well-defined enough for the first number to mean anything.

Raw agreement is reported alongside kappa in both cases, because kappa is a correction to raw
agreement and reading it without the thing it corrects invites misreading. A high raw
agreement with a low kappa is the specific failure to watch for here: it means the reviewer
accepted nearly everything, so agreement is close to what guessing the majority label would
achieve, and the review has confirmed little.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from kda.features.curriculum_authoring.errors import NoReviewsError, SingleReviewerError
from kda.features.curriculum_authoring.refinement import CandidateGraph
from kda.features.curriculum_authoring.review import EdgeReview, Verdict, reviewers_of


@dataclass(frozen=True, slots=True)
class ModelExpertAgreement:
    """How the expert judged what the model proposed."""

    reviewer: str
    reviewed: int
    accepted: int
    rejected: int
    reversed_count: int
    proposed: int

    @property
    def acceptance_rate(self) -> float:
        return self.accepted / self.reviewed

    @property
    def direction_error_rate(self) -> float:
        """Of the relations the expert agreed exist, how many the model pointed the wrong way.

        Reported separately from acceptance because the two failures are different claims. A
        model that finds the right pairs and reverses them is more useful than one that
        invents pairs, and a single rate would hide which is happening.
        """
        related = self.accepted + self.reversed_count
        return 0.0 if related == 0 else self.reversed_count / related

    @property
    def coverage(self) -> float:
        return 0.0 if self.proposed == 0 else self.reviewed / self.proposed

    def render(self) -> str:
        return (
            f"{self.reviewer}: accepted {self.acceptance_rate:.3f} "
            f"({self.accepted}/{self.reviewed}), reversed {self.reversed_count}, "
            f"rejected {self.rejected}, coverage {self.coverage:.3f}"
        )


@dataclass(frozen=True, slots=True)
class InterRaterAgreement:
    """How two experts compared on the edges they both judged."""

    first: str
    second: str
    compared: int
    agreed: int
    kappa: float

    @property
    def raw_agreement(self) -> float:
        return self.agreed / self.compared

    def render(self) -> str:
        return (
            f"{self.first} vs {self.second}: raw {self.raw_agreement:.3f} "
            f"({self.agreed}/{self.compared}), kappa {self.kappa:.3f}"
        )


def model_expert_agreement(
    candidate: CandidateGraph, reviews: Sequence[EdgeReview], reviewer: str
) -> ModelExpertAgreement:
    theirs = [review for review in reviews if review.reviewer == reviewer]
    if not theirs:
        raise NoReviewsError(f"{reviewer!r} has reviewed nothing.")

    counted = {review.pair: review.verdict for review in theirs}
    return ModelExpertAgreement(
        reviewer=reviewer,
        reviewed=len(counted),
        accepted=sum(1 for v in counted.values() if v is Verdict.ACCEPT),
        rejected=sum(1 for v in counted.values() if v is Verdict.REJECT),
        reversed_count=sum(1 for v in counted.values() if v is Verdict.REVERSE),
        proposed=len(candidate.graph.edges),
    )


def inter_rater_agreement(
    reviews: Sequence[EdgeReview], first: str, second: str
) -> InterRaterAgreement:
    """Cohen's kappa over the edges both reviewers judged.

    Cohen's rather than Fleiss' because this compares exactly two raters. Only edges both
    judged are compared: including one where the other was silent would be scoring a
    disagreement nobody expressed.
    """
    if first == second:
        raise SingleReviewerError(first)

    by_first = {r.pair: r.verdict for r in reviews if r.reviewer == first}
    by_second = {r.pair: r.verdict for r in reviews if r.reviewer == second}
    shared = sorted(set(by_first) & set(by_second))
    if not shared:
        raise NoReviewsError(f"{first!r} and {second!r} have no edge in common.")

    labels = [(by_first[pair], by_second[pair]) for pair in shared]
    agreed = sum(1 for a, b in labels if a is b)
    return InterRaterAgreement(
        first=first,
        second=second,
        compared=len(shared),
        agreed=agreed,
        kappa=cohens_kappa(labels),
    )


def cohens_kappa(labels: Sequence[tuple[Verdict, Verdict]]) -> float:
    """Agreement corrected for what two raters would reach by chance.

    kappa = (observed - expected) / (1 - expected), where expected is the agreement implied by
    each rater's own marginal frequencies. When both raters use one label for everything the
    expected agreement is 1, the denominator vanishes, and kappa is undefined; that is
    reported as 0.0 rather than as perfect agreement, because unanimity on a single label
    carries no information about whether the raters can tell the categories apart.
    """
    total = len(labels)
    if total == 0:
        raise NoReviewsError("No labels to compare.")

    observed = sum(1 for a, b in labels if a is b) / total
    expected = 0.0
    for verdict in Verdict:
        first_share = sum(1 for a, _ in labels if a is verdict) / total
        second_share = sum(1 for _, b in labels if b is verdict) / total
        expected += first_share * second_share

    if expected >= 1.0:
        return 0.0
    return (observed - expected) / (1.0 - expected)


def available_pairings(reviews: Sequence[EdgeReview]) -> tuple[tuple[str, str], ...]:
    """Every pair of reviewers who could be compared, so a caller need not guess."""
    reviewers = reviewers_of(reviews)
    return tuple(
        (first, second)
        for index, first in enumerate(reviewers)
        for second in reviewers[index + 1 :]
    )
