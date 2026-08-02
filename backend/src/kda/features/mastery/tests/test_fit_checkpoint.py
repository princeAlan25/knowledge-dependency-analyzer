"""The checkpoint that makes an interrupted fit resumable.

An earlier run reached 341 of 527 components over about an hour, was killed with the process,
and lost every one of them. These tests cover the recovery path and, as importantly, the
refusal to resume across a configuration change: silently mixing fits produced under different
settings would corrupt a result with nothing visible going wrong.
"""

import json
from pathlib import Path

import pytest

from kda.domain import KnowledgeComponentId, Probability
from kda.features.mastery.fit_cli import (
    CheckpointMismatchError,
    _append,
    _checkpoint_writer,
    _fingerprint,
    _resume,
)
from kda.features.mastery.posterior import BktParameters

FINGERPRINT: dict[str, object] = {
    "parquet": "data/raw/log.parquet",
    "parquet_bytes": 1024,
    "minimum_students": 50,
    "num_fits": 5,
    "seed": 20260801,
}


def parameters(prior: float = 0.3) -> BktParameters:
    return BktParameters(
        prior=Probability(prior),
        learns=Probability(0.12),
        guesses=Probability(0.18),
        slips=Probability(0.07),
    )


def write(path: Path, fingerprint: dict[str, object], components: dict[str, float]) -> None:
    with _checkpoint_writer(path, fingerprint) as handle:
        for name, prior in components.items():
            _append(handle, KnowledgeComponentId(name), parameters(prior))


def test_nothing_to_resume_from_is_not_an_error(tmp_path: Path) -> None:
    assert _resume(tmp_path / "absent.jsonl", FINGERPRINT) == {}


def test_a_written_fit_comes_back_intact(tmp_path: Path) -> None:
    path = tmp_path / "checkpoint.jsonl"
    write(path, FINGERPRINT, {"addition_1": 0.42})

    resumed = _resume(path, FINGERPRINT)

    assert list(resumed) == [KnowledgeComponentId("addition_1")]
    assert resumed[KnowledgeComponentId("addition_1")] == parameters(0.42)


def test_every_fit_written_before_an_interruption_survives_it(tmp_path: Path) -> None:
    """The failure this exists for: the process dies, the completed work does not."""
    path = tmp_path / "checkpoint.jsonl"
    with _checkpoint_writer(path, FINGERPRINT) as handle:
        for index in range(5):
            _append(handle, KnowledgeComponentId(f"kc{index}"), parameters(0.1 * index))
        # No clean shutdown, no final write: the file is read exactly as it stands here.
        partial = _resume(path, FINGERPRINT)

    assert len(partial) == 5


def test_resuming_twice_appends_rather_than_starting_over(tmp_path: Path) -> None:
    path = tmp_path / "checkpoint.jsonl"
    write(path, FINGERPRINT, {"a": 0.1})
    write(path, FINGERPRINT, {"b": 0.2})

    assert sorted(_resume(path, FINGERPRINT)) == ["a", "b"]


def test_the_fingerprint_is_written_once_not_per_append(tmp_path: Path) -> None:
    path = tmp_path / "checkpoint.jsonl"
    write(path, FINGERPRINT, {"a": 0.1})
    write(path, FINGERPRINT, {"b": 0.2})

    headers = [
        line
        for line in path.read_text(encoding="utf-8").splitlines()
        if json.loads(line).get("seed") is not None
    ]
    assert len(headers) == 1


def test_a_checkpoint_from_a_different_configuration_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "checkpoint.jsonl"
    write(path, FINGERPRINT, {"a": 0.1})

    with pytest.raises(CheckpointMismatchError, match="num_fits"):
        _resume(path, {**FINGERPRINT, "num_fits": 10})


def test_a_checkpoint_from_a_different_dataset_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "checkpoint.jsonl"
    write(path, FINGERPRINT, {"a": 0.1})

    with pytest.raises(CheckpointMismatchError, match="parquet_bytes"):
        _resume(path, {**FINGERPRINT, "parquet_bytes": 2048})


def test_the_refusal_names_every_setting_that_differs(tmp_path: Path) -> None:
    path = tmp_path / "checkpoint.jsonl"
    write(path, FINGERPRINT, {"a": 0.1})

    with pytest.raises(CheckpointMismatchError) as raised:
        _resume(path, {**FINGERPRINT, "seed": 1, "num_fits": 9})

    assert "seed" in str(raised.value)
    assert "num_fits" in str(raised.value)


def test_the_fingerprint_reflects_the_settings_that_change_a_fit(tmp_path: Path) -> None:
    parquet = tmp_path / "log.parquet"
    parquet.write_bytes(b"x" * 64)

    first = _fingerprint(parquet=parquet, minimum_students=50, num_fits=5, seed=1)
    same = _fingerprint(parquet=parquet, minimum_students=50, num_fits=5, seed=1)
    different = _fingerprint(parquet=parquet, minimum_students=50, num_fits=5, seed=2)

    assert first == same
    assert first != different
    assert first["parquet_bytes"] == 64
