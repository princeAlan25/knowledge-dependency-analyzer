"""Turning a directory of artifacts into the evaluation response.

The one rule here: a file that cannot be read must not take down the studies that can. A
results directory accumulates over a project, and a screen that returns 500 because one old
file has a field the schema has since renamed is a screen nobody trusts during a defense.
Anything unusable is named, with the reason, alongside what did load.
"""

from pathlib import Path

from pydantic import ValidationError

from kda.features.evaluation_results.artifacts import load_all
from kda.features.evaluation_results.errors import MalformedArtifactError
from kda.features.evaluation_results.schemas import (
    GAP_LOCALISATION,
    PREDICTIVE_ACCURACY,
    USABILITY,
    USABILITY_NOT_MEASURED,
    EvaluationResponse,
    GapLocalisationResponse,
    NotMeasuredResponse,
    PredictiveAccuracyResponse,
    UnreadableArtifactResponse,
)

PREDICTIVE_NOT_MEASURED = (
    "Not yet measured. Run evaluation/predictive_accuracy.py; it writes a timestamped artifact "
    "to evaluation/results and this page reads it from there."
)
GAP_NOT_MEASURED = (
    "Not yet measured. Run evaluation/gap_localisation.py; it writes a timestamped artifact to "
    "evaluation/results and this page reads it from there."
)


def collect(results_dir: Path) -> EvaluationResponse:
    predictive: list[PredictiveAccuracyResponse] = []
    gap: list[GapLocalisationResponse] = []
    unreadable: list[UnreadableArtifactResponse] = []
    usability_seen = False

    for artifact in load_all(results_dir):
        if artifact.study == USABILITY:
            usability_seen = True
            unreadable.append(
                UnreadableArtifactResponse(
                    artifact=artifact.path.name,
                    reason=(
                        "A usability run exists but this screen has no view for it. The study "
                        "is reported in the thesis rather than here."
                    ),
                )
            )
            continue

        try:
            if artifact.study == PREDICTIVE_ACCURACY:
                predictive.append(PredictiveAccuracyResponse.of(artifact))
            elif artifact.study == GAP_LOCALISATION:
                gap.append(GapLocalisationResponse.of(artifact))
            else:
                unreadable.append(
                    UnreadableArtifactResponse(
                        artifact=artifact.path.name,
                        reason=f"Unrecognised study {artifact.study!r}.",
                    )
                )
        except (MalformedArtifactError, ValidationError) as error:
            unreadable.append(
                UnreadableArtifactResponse(artifact=artifact.path.name, reason=_reason(error))
            )

    not_measured: list[NotMeasuredResponse] = []
    if not predictive:
        not_measured.append(
            NotMeasuredResponse(study=PREDICTIVE_ACCURACY, reason=PREDICTIVE_NOT_MEASURED)
        )
    if not gap:
        not_measured.append(NotMeasuredResponse(study=GAP_LOCALISATION, reason=GAP_NOT_MEASURED))
    if not usability_seen:
        not_measured.append(NotMeasuredResponse(study=USABILITY, reason=USABILITY_NOT_MEASURED))

    return EvaluationResponse(
        predictive_accuracy=predictive,
        gap_localisation=gap,
        not_measured=not_measured,
        unreadable=unreadable,
    )


def _reason(error: Exception) -> str:
    """One line. A pydantic ValidationError's full text is a paragraph per field."""
    return str(error).splitlines()[0]
