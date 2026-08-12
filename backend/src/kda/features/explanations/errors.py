class ExplanationError(Exception):
    """An explanation could not be produced."""


class ExplainerUnavailableError(ExplanationError):
    """The gateway could not be reached, or no model is configured.

    Distinct from a fault: this is the ordinary state when nobody has started OmniRoute, and
    the screen is built to lose a paragraph rather than break. It maps to 503 so a client can
    tell "not available right now" from "your request was wrong".
    """

    def __init__(self, detail: str) -> None:
        super().__init__(
            f"no explanation could be written: {detail}. The measured figures on the screen "
            "are unaffected - they are computed by this system, not by a language model."
        )
        self.detail = detail


class EmptyExplanationError(ExplanationError):
    """The model answered with nothing usable.

    Reported rather than passed through. An empty paragraph under a heading reads as though
    the system had nothing to say about its own result.
    """

    def __init__(self) -> None:
        super().__init__("the model returned an empty answer, so nothing is shown.")
