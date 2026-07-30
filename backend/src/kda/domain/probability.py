import math
from dataclasses import dataclass


class InvalidProbabilityError(ValueError):
    def __init__(self, value: float) -> None:
        super().__init__(
            f"{value!r} is not a probability. A NaN or out-of-range value here means a fit "
            "diverged or a parameter was read from the wrong column, and it would otherwise "
            "propagate silently into a mastery estimate."
        )
        self.value = value


@dataclass(frozen=True, slots=True, order=True)
class Probability:
    """A number in [0, 1], validated at construction.

    BKT's failure mode is a NaN prior that looks like a number all the way to the report, so
    the type refuses to hold one rather than trusting every caller to check.
    """

    value: float

    def __post_init__(self) -> None:
        if math.isnan(self.value) or not 0.0 <= self.value <= 1.0:
            raise InvalidProbabilityError(self.value)

    def __float__(self) -> float:
        return self.value

    def __str__(self) -> str:
        return f"{self.value:.4f}"

    @property
    def complement(self) -> "Probability":
        return Probability(1.0 - self.value)

    def exceeds(self, threshold: "Probability") -> bool:
        return self.value >= threshold.value


CERTAIN = Probability(1.0)
IMPOSSIBLE = Probability(0.0)
