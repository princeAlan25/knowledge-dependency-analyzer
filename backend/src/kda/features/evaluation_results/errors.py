class EvaluationResultsError(Exception):
    """An evaluation artifact could not be read or did not contain what it claimed to."""


class MalformedArtifactError(EvaluationResultsError):
    """A file in the results directory is not a usable artifact.

    Raised rather than substituted for, because the alternative — filling a missing metric with
    a default — would put a number on screen that no run produced. Every figure this slice
    serves must be traceable to a file that actually contains it.
    """
