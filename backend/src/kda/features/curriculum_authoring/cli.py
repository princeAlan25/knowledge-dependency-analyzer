"""Build a candidate prerequisite DAG for one sub-domain from recorded proposals.

    uv run --project backend python -m kda.features.curriculum_authoring.cli \\
        --concepts docs/examples/example-concepts.txt \\
        --proposals docs/examples/example-proposals.jsonl \\
        --sub-domain fractions

Reads the concept list, replays whatever answers have been recorded for it, resolves
contradictions, breaks cycles, and reports the candidate graph together with everything that
was removed and why. No model is called: see `recorded.py` for why the record rather than the
model is what a result is built from.

`--reviews` additionally scores an expert review, reporting model-expert agreement for each
reviewer and inter-rater agreement for each pair of them.
"""

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from kda.domain import KnowledgeComponentId
from kda.features.curriculum_authoring.agreement import (
    available_pairings,
    inter_rater_agreement,
    model_expert_agreement,
)
from kda.features.curriculum_authoring.concepts import read_concept_list
from kda.features.curriculum_authoring.errors import CurriculumAuthoringError
from kda.features.curriculum_authoring.proposals import ProposalSet
from kda.features.curriculum_authoring.recorded import RecordedProposer
from kda.features.curriculum_authoring.refinement import CandidateGraph, refine
from kda.features.curriculum_authoring.review import EdgeReview, Verdict, reviewers_of


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--concepts", type=Path, required=True)
    parser.add_argument("--proposals", type=Path, required=True)
    parser.add_argument("--sub-domain", required=True)
    parser.add_argument("--reviews", type=Path, default=None)
    arguments = parser.parse_args(argv)

    try:
        concepts = read_concept_list(arguments.concepts, arguments.sub_domain)
    except CurriculumAuthoringError as error:
        sys.stderr.write(f"{error}\n")
        return 2

    pairs = concepts.ordered_pairs()
    proposer = RecordedProposer.from_file(arguments.proposals)
    missing = proposer.missing(pairs)

    try:
        proposals = ProposalSet(concepts, tuple(proposer.propose(pairs)))
        candidate = refine(proposals)
    except CurriculumAuthoringError as error:
        sys.stderr.write(f"{error}\n")
        return 2

    sys.stdout.write(f"concepts   {len(concepts)} from {concepts.source}\n")
    sys.stdout.write(f"pairs      {len(pairs)} ordered, {len(missing)} never asked\n")
    sys.stdout.write(f"proposals  {proposals.render()}\n")
    sys.stdout.write(f"candidate  {candidate.render()}\n")

    if candidate.removed:
        sys.stdout.write("\nremoved:\n")
        for removal in candidate.removed:
            sys.stdout.write(f"  {removal.render()}\n")

    sys.stdout.write("\ncandidate edges:\n")
    for edge in candidate.graph.edges:
        sys.stdout.write(f"  {edge.prerequisite} -> {edge.dependent}\n")

    if missing:
        sys.stdout.write(
            f"\n{len(missing)} pair(s) have no recorded answer. Coverage is "
            f"{proposals.coverage:.3f}; any rate below describes what was asked, not the "
            "sub-domain.\n"
        )

    if arguments.reviews is not None:
        return _report_reviews(arguments.reviews, candidate)
    return 0


def _report_reviews(path: Path, candidate: CandidateGraph) -> int:
    reviews = read_reviews(path)
    if not reviews:
        sys.stderr.write(f"{path} holds no reviews.\n")
        return 2

    sys.stdout.write("\nmodel-expert agreement:\n")
    for reviewer in reviewers_of(reviews):
        sys.stdout.write(f"  {model_expert_agreement(candidate, reviews, reviewer).render()}\n")

    pairings = available_pairings(reviews)
    if not pairings:
        sys.stdout.write(
            "\ninter-rater agreement: not computed, one reviewer only. A single review "
            "cannot show whether the task is well enough defined for the rates above to "
            "mean anything.\n"
        )
        return 0

    sys.stdout.write("\ninter-rater agreement:\n")
    for first, second in pairings:
        sys.stdout.write(f"  {inter_rater_agreement(reviews, first, second).render()}\n")
    return 0


def read_reviews(path: Path) -> list[EdgeReview]:
    """Reviews as JSON Lines, the shape the review screen will post."""
    if not path.is_file():
        return []
    reviews: list[EdgeReview] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        reviews.append(
            EdgeReview(
                reviewer=str(record["reviewer"]),
                prerequisite=KnowledgeComponentId(str(record["prerequisite"])),
                dependent=KnowledgeComponentId(str(record["dependent"])),
                verdict=Verdict(str(record["verdict"])),
                reviewed_at=_parse_time(str(record.get("reviewed_at", ""))),
                note=str(record.get("note", "")),
            )
        )
    return reviews


def _parse_time(value: str) -> datetime:
    if not value:
        return datetime.now(UTC)
    parsed = datetime.fromisoformat(value)
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


if __name__ == "__main__":
    sys.exit(main())
