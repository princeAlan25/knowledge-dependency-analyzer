"""The HTTP shape of an evaluation artifact.

These models are deliberately close to the artifact format rather than a convenient summary of
it. A response shape that dropped fields would make the screen a second, lossier record of the
evaluation, and the first question in a viva about any number on screen is where it came from.

Fields absent from an artifact stay absent here. Every optional field below is optional because
some real run does not have it, and none is optional so that a default can be substituted.
"""

from typing import Any, Self, TypeVar

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from kda.features.evaluation_results.artifacts import Artifact
from kda.features.evaluation_results.errors import MalformedArtifactError

# Studies whose artifacts have a defined shape here. Anything else on disk is reported as an
# unrecognised study rather than silently dropped, so a new evaluation script does not
# disappear from the screen without explanation.
PREDICTIVE_ACCURACY = "predictive_accuracy"
GAP_LOCALISATION = "gap_localisation"
USABILITY = "usability"

SectionT = TypeVar("SectionT", bound=BaseModel)

USABILITY_NOT_MEASURED = (
    "Not yet measured. The System Usability Scale needs 5 to 8 consented participants working "
    "through the practice and review screens; no session has been run, so there is no number "
    "to report."
)


class _Artifact(BaseModel):
    """Parsed from JSON written by a script, so unknown keys are tolerated but nothing is faked."""

    model_config = ConfigDict(extra="ignore")


class DatasetProvenanceResponse(_Artifact):
    name: str
    rows: int
    problem_log_sha256: str
    reduced_parquet_sha256: str
    reduced_by_commit: str


class RunProvenanceResponse(_Artifact):
    artifact: str = Field(description="Filename under evaluation/results, not a full path")
    study: str
    commit: str
    reproducible: bool = Field(
        description=(
            "False when the commit is suffixed -dirty, meaning the run came from a modified "
            "working tree and cannot be reproduced from the commit it names"
        )
    )
    seed: int
    started_utc: str
    duration_seconds: float
    dataset: DatasetProvenanceResponse

    @classmethod
    def of(cls, artifact: Artifact) -> "RunProvenanceResponse":
        return cls(
            artifact=artifact.path.name,
            study=artifact.study,
            commit=artifact.commit,
            reproducible=artifact.reproducible,
            seed=artifact.seed,
            started_utc=artifact.started_utc,
            duration_seconds=_float(artifact.body, "duration_seconds"),
            dataset=_sub(DatasetProvenanceResponse, artifact, "dataset"),
        )


class PredictiveMetricsResponse(_Artifact):
    weighted_component_auc: float = Field(
        description="Per-component AUC weighted by predictions. The headline figure."
    )
    mean_component_auc: float
    median_component_auc: float
    pooled_auc: float = Field(
        description=(
            "AUC over all predictions pooled into one ranking. Higher than the per-component "
            "figures because it rewards separating easy components from hard ones, which is "
            "not the question a mastery estimate is asked."
        )
    )
    rmse: float
    components_scored: int
    components_skipped: int
    predictions: int


class PreprocessingResponse(_Artifact):
    split_unit: str
    heldout_fraction: float
    minimum_students: int
    minimum_sequence: int
    num_fits: int
    components_in_log: int
    components_fittable: int
    components_targeted: int


class ComponentAccuracyResponse(_Artifact):
    """One knowledge component's held-out result.

    Sent in full rather than pre-binned. The spread is the point: a single mean over 527
    components hides that some are near chance, and binning server-side would fix the reader's
    view of the distribution to whatever bucket width happened to be chosen here.
    """

    component: str
    auc: float
    rmse: float
    predictions: int
    test_students: int
    train_students: int
    guesses: float
    slips: float
    prior: float
    learns: float

    @classmethod
    def of(cls, row: dict[str, Any]) -> Self:
        parameters = row.get("parameters")
        if not isinstance(parameters, dict):
            raise MalformedArtifactError(
                f"per-component row for {row.get('component')!r} has no fitted parameters"
            )
        return cls.model_validate({**row, **parameters})


class PredictiveAccuracyResponse(_Artifact):
    provenance: RunProvenanceResponse
    partial: bool = Field(
        description="True when the run stopped early, so the metrics cover only what it reached"
    )
    metrics: PredictiveMetricsResponse
    preprocessing: PreprocessingResponse
    per_component: list[ComponentAccuracyResponse]

    @classmethod
    def of(cls, artifact: Artifact) -> "PredictiveAccuracyResponse":
        rows = artifact.body.get("per_component")
        if not isinstance(rows, list):
            raise MalformedArtifactError(f"{artifact.path.name} has no per-component results")
        return cls(
            provenance=RunProvenanceResponse.of(artifact),
            partial=bool(artifact.body.get("partial", False)),
            metrics=_sub(PredictiveMetricsResponse, artifact, "metrics"),
            preprocessing=_sub(PreprocessingResponse, artifact, "preprocessing"),
            per_component=[ComponentAccuracyResponse.of(row) for row in rows],
        )


class GapParametersResponse(_Artifact):
    """Mean fitted parameters of the true gap, grouped by what the tracer concluded about it.

    Present only in runs that recorded it. This is the diagnostic behind the headline: it
    separates a traversal that walked to the wrong place from one that walked to the right
    place and could not tell mastery from a lucky guess once it arrived.
    """

    n: float
    guesses: float
    slips: float
    prior: float
    learns: float


class BudgetPointResponse(_Artifact):
    budget: int = Field(description="Maximum probes the tracer was allowed for the whole walk")
    trials: int
    exact: int
    exact_rate: float
    exact_rate_low: float = Field(description="Wilson score interval, lower bound")
    exact_rate_high: float = Field(description="Wilson score interval, upper bound")
    mean_probes: float
    median_probes: float
    mean_visited: float
    budget_exhausted: int = Field(description="Trials that ran out of probes before halting")
    fitted_trials: int
    fitted_exact: int
    pooled_trials: int
    pooled_exact: int
    verdicts: dict[str, int] | None = None
    gap_parameters_by_verdict: dict[str, GapParametersResponse] | None = None


class ThresholdSweepResponse(_Artifact):
    threshold: float
    per_budget: list[BudgetPointResponse]


class GapLocalisationConfigurationResponse(_Artifact):
    learners_requested: int
    learners_simulated: int
    thresholds: list[float]
    budgets: list[int]
    reference_threshold: float
    probes_per_component: int
    responses_per_component: int
    minimum_estimable_ancestors: int
    components_in_graph: int
    edges_in_graph: int
    candidate_failed_components: int
    parameters_fitted: int
    parameters_pooled: int


class GapLocalisationResponse(_Artifact):
    provenance: RunProvenanceResponse
    configuration: GapLocalisationConfigurationResponse
    per_threshold: list[ThresholdSweepResponse]

    @classmethod
    def of(cls, artifact: Artifact) -> "GapLocalisationResponse":
        sweeps = artifact.body.get("per_threshold")
        if not isinstance(sweeps, list):
            raise MalformedArtifactError(f"{artifact.path.name} has no per-threshold results")
        return cls(
            provenance=RunProvenanceResponse.of(artifact),
            configuration=_sub(GapLocalisationConfigurationResponse, artifact, "configuration"),
            per_threshold=[ThresholdSweepResponse.model_validate(sweep) for sweep in sweeps],
        )


class NotMeasuredResponse(BaseModel):
    """A study the project intends to report and has not run.

    Named explicitly rather than omitted. A screen listing two of three studies reads as though
    the third does not exist; one that says the third has not been measured is the truth.
    """

    study: str
    reason: str


class UnreadableArtifactResponse(BaseModel):
    artifact: str
    reason: str


class EvaluationResponse(BaseModel):
    """Every run on disk, grouped by study, newest first within each.

    Runs are listed rather than reduced to the newest, because a study can legitimately be run
    more than once to answer different questions - a sweep across thresholds and a sweep across
    probe budgets are both gap localisation - and choosing one for the reader would hide the
    other.
    """

    predictive_accuracy: list[PredictiveAccuracyResponse]
    gap_localisation: list[GapLocalisationResponse]
    not_measured: list[NotMeasuredResponse]
    unreadable: list[UnreadableArtifactResponse]


def _float(body: object, key: str) -> float:
    if isinstance(body, dict):
        value = body.get(key)
        if isinstance(value, int | float):
            return float(value)
    raise MalformedArtifactError(f"artifact has no numeric {key!r}")


def _sub(model: type[SectionT], artifact: Artifact, key: str) -> SectionT:
    section = artifact.body.get(key)
    if not isinstance(section, dict):
        raise MalformedArtifactError(f"{artifact.path.name} has no {key!r} section")
    try:
        return model.model_validate(section)
    except ValidationError as error:
        raise MalformedArtifactError(
            f"{artifact.path.name} has an unusable {key!r} section: {error}"
        ) from error
