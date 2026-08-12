"""What the commit stamped on a result is allowed to claim.

Against a real repository rather than a stubbed git, because the behaviour under test is
precisely what git reports about a working tree, and a stub would only assert that I had
guessed its output correctly. The repositories here are built in a temporary directory and
configured to ignore any global git settings, so the result does not depend on the machine.
"""

import json
import subprocess
from pathlib import Path

from kda.platform.provenance import (
    UNKNOWN,
    current_commit,
    dataset_provenance,
    reproducible,
)

ARTIFACT = "study_20260812T175446Z.json"


def build_repository(root: Path) -> Path:
    """A repository holding one source file and one already-committed result."""
    _git(root, "init", "--quiet")
    _git(root, "config", "user.name", "Test")
    _git(root, "config", "user.email", "test@example.invalid")
    _git(root, "config", "commit.gpgsign", "false")
    # Otherwise a globally configured hooks path runs this project's hooks in the fixture.
    _git(root, "config", "core.hooksPath", str(root / "absent-hooks"))

    (root / "source.py").write_text("x = 1\n", encoding="utf-8")
    results = root / "evaluation" / "results"
    results.mkdir(parents=True)
    (results / "earlier.json").write_text("{}\n", encoding="utf-8")

    _git(root, "add", "-A")
    _git(root, "commit", "--quiet", "-m", "initial")
    return root


def _git(repository: Path, *arguments: str) -> None:
    subprocess.run(["git", *arguments], cwd=repository, check=True, capture_output=True)


def test_a_clean_tree_is_recorded_as_a_commit_a_run_can_be_repeated_from(
    tmp_path: Path,
) -> None:
    commit = current_commit(build_repository(tmp_path))

    assert reproducible(commit)
    assert len(commit) == 40


def test_a_modified_source_file_marks_the_result_dirty(tmp_path: Path) -> None:
    repository = build_repository(tmp_path)
    (repository / "source.py").write_text("x = 2\n", encoding="utf-8")

    assert not reproducible(current_commit(repository))


def test_an_uncommitted_source_file_marks_the_result_dirty(tmp_path: Path) -> None:
    """How the first two runs of study 2 came to be dirty: the study script was untracked."""
    repository = build_repository(tmp_path)
    (repository / "study.py").write_text("", encoding="utf-8")

    assert not reproducible(current_commit(repository))


def test_a_result_written_by_an_earlier_run_does_not_mark_the_next_one_dirty(
    tmp_path: Path,
) -> None:
    """The regression this module exists for.

    Two studies run back to back: the first writes its artifact, and the second was then
    stamped unreproducible because that artifact was sitting in the tree. Nothing about the
    code had changed between them.
    """
    repository = build_repository(tmp_path)
    (repository / "evaluation" / "results" / ARTIFACT).write_text("{}\n", encoding="utf-8")

    assert reproducible(current_commit(repository))


def test_an_edited_earlier_result_does_not_mark_it_dirty_either(tmp_path: Path) -> None:
    repository = build_repository(tmp_path)
    earlier = repository / "evaluation" / "results" / "earlier.json"
    earlier.write_text('{"edited": true}\n', encoding="utf-8")

    assert reproducible(current_commit(repository))


def test_a_source_change_is_still_caught_alongside_a_new_result(tmp_path: Path) -> None:
    """The exclusion narrows what counts as a modification; it must not disable the check."""
    repository = build_repository(tmp_path)
    (repository / "evaluation" / "results" / ARTIFACT).write_text("{}\n", encoding="utf-8")
    (repository / "source.py").write_text("x = 3\n", encoding="utf-8")

    assert not reproducible(current_commit(repository))


def test_a_directory_that_is_not_a_repository_yields_no_commit(tmp_path: Path) -> None:
    assert current_commit(tmp_path) == UNKNOWN


def test_a_commit_that_could_not_be_determined_is_not_reproducible() -> None:
    """Silence from git must not read as a clean tree."""
    assert not reproducible(UNKNOWN)


def test_a_missing_reduction_report_is_named_rather_than_omitted(tmp_path: Path) -> None:
    assert dataset_provenance(tmp_path / "absent.json") == {"reduction_report": "missing"}


def test_the_reduction_report_identifies_what_was_fitted(tmp_path: Path) -> None:
    report = tmp_path / "report.json"
    report.write_text(
        json.dumps(
            {
                "source_sha256": "a" * 64,
                "destination_sha256": "b" * 64,
                "rows_read": 1_234_567,
                "commit": "c" * 40,
            }
        ),
        encoding="utf-8",
    )

    assert dataset_provenance(report) == {
        "name": "junyi_2015_chang",
        "problem_log_sha256": "a" * 64,
        "reduced_parquet_sha256": "b" * 64,
        "rows": 1_234_567,
        "reduced_by_commit": "c" * 40,
    }
