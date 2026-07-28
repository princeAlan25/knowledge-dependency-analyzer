import importlib.util
from enum import Enum

from kda.features.mastery.errors import (
    BrokenMasteryBackendError,
    MasteryBackendUnavailableError,
)

# pyBKT ships two implementations of the expectation step. The compiled one (Eigen +
# OpenMP, built from source-cpp) is correct. The pure-Python fallback shipped in the
# py3-none-any wheel is not: see BrokenMasteryBackendError for the defect. Presence of
# this compiled module is what distinguishes them.
_COMPILED_E_STEP_MODULE = "pyBKT.fit.E_step"

_REMEDIATION = (
    "pyBKT publishes compiled wheels for manylinux only; there is no Windows wheel, and "
    "its setup.py passes GCC flags that MSVC rejects. Run the backend on Linux (WSL2 or a "
    "container)."
)


class MasteryBackend(Enum):
    COMPILED = "compiled"
    PURE_PYTHON = "pure_python"


def detect_mastery_backend() -> MasteryBackend:
    try:
        spec = importlib.util.find_spec(_COMPILED_E_STEP_MODULE)
    except ModuleNotFoundError as exc:
        raise MasteryBackendUnavailableError(str(exc)) from exc
    return MasteryBackend.COMPILED if spec is not None else MasteryBackend.PURE_PYTHON


def verify_mastery_backend() -> MasteryBackend:
    """Fail fast at startup rather than let a silently broken estimator reach results."""
    backend = detect_mastery_backend()
    if backend is MasteryBackend.PURE_PYTHON:
        raise BrokenMasteryBackendError(_REMEDIATION)
    return backend
