"""Reads the artifacts written by the scripts under `evaluation/` and serves them unchanged.

This slice computes no metric. It exists so that results can be seen without opening a JSON
file, and so that every figure shown carries the commit, seed and dataset hashes that produced
it. If a number is not in an artifact, it does not appear.
"""

from kda.features.evaluation_results.artifacts import Artifact, load_all
from kda.features.evaluation_results.errors import (
    EvaluationResultsError,
    MalformedArtifactError,
)
from kda.features.evaluation_results.service import collect

__all__ = [
    "Artifact",
    "EvaluationResultsError",
    "MalformedArtifactError",
    "collect",
    "load_all",
]
