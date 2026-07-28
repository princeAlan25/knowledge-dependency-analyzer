import importlib.machinery
import importlib.util

import pytest

from kda.features.mastery import (
    BrokenMasteryBackendError,
    MasteryBackend,
    MasteryBackendUnavailableError,
    detect_mastery_backend,
    verify_mastery_backend,
)


def _found(name: str) -> importlib.machinery.ModuleSpec:
    return importlib.machinery.ModuleSpec(name, loader=None)


def _absent(name: str) -> None:
    return None


def test_missing_compiled_e_step_is_reported_as_pure_python(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(importlib.util, "find_spec", _absent)
    assert detect_mastery_backend() is MasteryBackend.PURE_PYTHON


def test_present_compiled_e_step_is_reported_as_compiled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(importlib.util, "find_spec", _found)
    assert detect_mastery_backend() is MasteryBackend.COMPILED


def test_verify_rejects_the_pure_python_build(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(importlib.util, "find_spec", _absent)
    with pytest.raises(BrokenMasteryBackendError) as caught:
        verify_mastery_backend()
    assert "manylinux" in caught.value.remediation


def test_verify_accepts_the_compiled_build(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(importlib.util, "find_spec", _found)
    assert verify_mastery_backend() is MasteryBackend.COMPILED


def test_absent_pybkt_is_distinguished_from_a_broken_build(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def raise_missing(name: str) -> None:
        raise ModuleNotFoundError("No module named 'pyBKT'")

    monkeypatch.setattr(importlib.util, "find_spec", raise_missing)
    with pytest.raises(MasteryBackendUnavailableError):
        detect_mastery_backend()
