"""Import a concept list and its recorded proposals, refine, and store for review.

    uv run --project backend python -m kda.features.curriculum_authoring.import_cli \\
        --concepts ../docs/curriculum/linear-equations-s1-s2.txt \\
        --proposals ../docs/examples/example-proposals.jsonl \\
        --sub-domain linear_equations

This is the step between the file-driven pipeline and the review screen. The pipeline works on
files because that is what makes a run reproducible; a lecturer cannot review a file, so the
result is written to the database once and read from there.

Re-importing replaces the candidate. Verdicts already recorded survive, because they are keyed
by sub-domain and edge rather than by a candidate row - an edge that comes through a re-import
unchanged keeps the judgement it was given.
"""

import argparse
import sys
from pathlib import Path

from kda.features.curriculum_authoring.concepts import read_concept_list
from kda.features.curriculum_authoring.errors import CurriculumAuthoringError
from kda.features.curriculum_authoring.proposals import ProposalSet
from kda.features.curriculum_authoring.recorded import RecordedProposer
from kda.features.curriculum_authoring.refinement import refine
from kda.features.curriculum_authoring.repository import SqlAlchemyCurriculumRepository
from kda.platform.database import session_scope


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--concepts", type=Path, required=True)
    parser.add_argument("--proposals", type=Path, required=True)
    parser.add_argument("--sub-domain", required=True)
    arguments = parser.parse_args(argv)

    try:
        concepts = read_concept_list(arguments.concepts, arguments.sub_domain)
        proposer = RecordedProposer.from_file(arguments.proposals)
        pairs = concepts.ordered_pairs()
        proposals = ProposalSet(concepts, tuple(proposer.propose(pairs)))
        candidate = refine(proposals)
    except CurriculumAuthoringError as error:
        sys.stderr.write(f"{error}\n")
        return 2

    display_names = _display_names(arguments.concepts)

    with session_scope() as session:
        SqlAlchemyCurriculumRepository(session).store_candidate(candidate, display_names)

    sys.stdout.write(f"{candidate.render()}\n")
    sys.stdout.write(
        f"stored {len(candidate.kept)} edge(s) for review and "
        f"{len(candidate.removed)} removal(s) for context, under {arguments.sub_domain!r}\n"
    )
    if proposals.coverage < 1.0:
        sys.stdout.write(
            f"coverage {proposals.coverage:.3f}: {len(proposer.missing(pairs))} of "
            f"{len(pairs)} ordered pairs have no recorded answer. The review will describe "
            "what was asked, not the whole sub-domain.\n"
        )
    return 0


def _display_names(path: Path) -> dict[str, str]:
    """Map each identifier back to the line a human wrote.

    The lecturer reads "solving simultaneous equations by cramers rule" as it appeared in the
    syllabus, not as the underscored identifier the pipeline uses.
    """
    from kda.features.curriculum_authoring.concepts import SOURCE_PREFIX, normalise

    names: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.lower().startswith(SOURCE_PREFIX):
            continue
        names.setdefault(str(normalise(line)), line)
    return names


if __name__ == "__main__":
    sys.exit(main())
