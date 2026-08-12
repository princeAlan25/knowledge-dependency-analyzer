"""Reading the evaluation artifacts back off disk, so results can be shown rather than quoted.

Every number the thesis reports is produced by a script in `evaluation/` and written to a
timestamped artifact carrying its metric, commit, seed, dataset and configuration. Those files
are the record. This reads them; it computes nothing.

That distinction is the whole point. A screen that recalculated a metric could disagree with
the artifact behind it, and then neither would be trustworthy. Anything shown here can be
traced to a file, and any figure the artifact does not contain simply is not displayed.

Every run is returned, not just the newest per study. A study can legitimately be run more than
once to answer different questions, and picking one for the reader would hide the other.
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class Artifact:
    """One evaluation run, exactly as it was written."""

    study: str
    path: Path
    started_utc: str
    commit: str
    seed: int
    dataset: Mapping[str, Any]
    body: Mapping[str, Any]

    @property
    def reproducible(self) -> bool:
        """False when the commit names no tree the run could be repeated from.

        Two cases: `-dirty`, meaning the tree carried changes that commit does not contain,
        and `unknown`, meaning git could not be asked at all. Neither can be re-run from, and
        saying so on screen is cheaper than someone discovering it in a viva.

        The same rule is applied by `kda.platform.provenance` where the commit is written.
        Deliberately restated here rather than imported: this slice is contractually barred
        from reaching into the platform layer, because an import from there is how live
        application state would find its way onto a screen that must only show what the
        artifacts say. One duplicated comparison is the cheaper side of that trade.
        """
        return self.commit != "unknown" and not self.commit.endswith("-dirty")


def load_all(results_dir: Path) -> tuple[Artifact, ...]:
    """Every artifact in the directory, grouped by study and newest first within each.

    A directory that does not exist is empty rather than an error: a clean checkout has run no
    evaluations, and the screen says so rather than failing.
    """
    if not results_dir.is_dir():
        return ()
    found = [_read(path) for path in sorted(results_dir.glob("*.json"))]
    return tuple(
        sorted(
            (a for a in found if a is not None),
            key=lambda a: (a.study, a.started_utc),
            reverse=True,
        )
    )


def _read(path: Path) -> Artifact | None:
    """A file that is not a recognisable artifact is skipped rather than crashing the page.

    The directory is written to by scripts and by people; something unparseable in it should
    not take down a screen that is showing four other studies correctly.
    """
    try:
        body = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(body, dict):
        return None

    study = body.get("study")
    started = body.get("started_utc")
    if not isinstance(study, str) or not isinstance(started, str):
        return None

    seed = body.get("seed")
    dataset = body.get("dataset")
    return Artifact(
        study=study,
        path=path,
        started_utc=started,
        commit=str(body.get("commit", "unknown")),
        seed=int(seed) if isinstance(seed, int) else 0,
        dataset=dataset if isinstance(dataset, dict) else {},
        body=body,
    )
