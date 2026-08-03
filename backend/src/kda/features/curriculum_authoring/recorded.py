"""Proposals replayed from a file rather than requested from a model.

This is not a stand-in for the live adapter; it is how a generation run becomes a result. A
model's answers are not reproducible - the same prompt on the same model can differ between
calls, and the model itself is withdrawn or revised over time - so a candidate DAG that could
only be rebuilt by asking again would not satisfy section 3 of the charter. The live adapter,
when it arrives, writes its answers here as it receives them; everything downstream then runs
from the record, and the thesis reports what was actually said rather than what the model
would say today.

It also means the whole pipeline runs, is tested and is demonstrable before any credentials
exist.

The file is JSON Lines: one answer per line, each carrying its own provenance, so a run that
dies part way leaves the answers it already paid for. That is the same reasoning as the fit
checkpoint in the mastery slice.
"""

import json
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import TextIO

from kda.domain import KnowledgeComponentId, Probability
from kda.features.curriculum_authoring.proposals import (
    EdgeProposal,
    ProposalProvenance,
    Relation,
)


def write_proposal(handle: TextIO, proposal: EdgeProposal) -> None:
    """Append one answer, flushed, so an interrupted run keeps what it has already spent."""
    handle.write(json.dumps(_to_record(proposal), sort_keys=True) + "\n")
    handle.flush()


def write_all(path: Path, proposals: Iterable[EdgeProposal]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    with path.open("w", encoding="utf-8") as handle:
        for proposal in proposals:
            write_proposal(handle, proposal)
            written += 1
    return written


def read_proposals(path: Path) -> tuple[EdgeProposal, ...]:
    if not path.is_file():
        return ()
    with path.open(encoding="utf-8") as handle:
        return tuple(_from_record(json.loads(line)) for line in handle if line.strip())


class RecordedProposer:
    """Serves answers already on disk, and says plainly when it has none.

    A pair with no recorded answer is skipped rather than guessed. `missing` then reports what
    a live run would still have to ask, which is what makes a resumed generation possible and
    keeps `ProposalSet.coverage` honest about how much of the sub-domain was actually asked.
    """

    def __init__(self, proposals: Iterable[EdgeProposal]) -> None:
        self._by_pair = {proposal.pair: proposal for proposal in proposals}

    @classmethod
    def from_file(cls, path: Path) -> "RecordedProposer":
        return cls(read_proposals(path))

    def propose(
        self, pairs: Sequence[tuple[KnowledgeComponentId, KnowledgeComponentId]]
    ) -> Iterable[EdgeProposal]:
        return [self._by_pair[pair] for pair in pairs if pair in self._by_pair]

    def missing(
        self, pairs: Sequence[tuple[KnowledgeComponentId, KnowledgeComponentId]]
    ) -> tuple[tuple[KnowledgeComponentId, KnowledgeComponentId], ...]:
        return tuple(pair for pair in pairs if pair not in self._by_pair)

    def __len__(self) -> int:
        return len(self._by_pair)


def _to_record(proposal: EdgeProposal) -> dict[str, object]:
    return {
        "prerequisite": str(proposal.prerequisite),
        "dependent": str(proposal.dependent),
        "relation": proposal.relation.value,
        "confidence": proposal.confidence.value,
        "model": proposal.provenance.model,
        "prompt_version": proposal.provenance.prompt_version,
        "temperature": proposal.provenance.temperature,
        "seed": proposal.provenance.seed,
        "requested_at": proposal.provenance.requested_at.isoformat(),
        "raw_response": proposal.provenance.raw_response,
    }


def _from_record(record: dict[str, object]) -> EdgeProposal:
    seed = record.get("seed")
    return EdgeProposal(
        prerequisite=KnowledgeComponentId(str(record["prerequisite"])),
        dependent=KnowledgeComponentId(str(record["dependent"])),
        relation=Relation(str(record["relation"])),
        confidence=Probability(float(str(record["confidence"]))),
        provenance=ProposalProvenance(
            model=str(record["model"]),
            prompt_version=str(record["prompt_version"]),
            temperature=float(str(record["temperature"])),
            seed=None if seed is None else int(str(seed)),
            requested_at=_parse_time(str(record["requested_at"])),
            raw_response=str(record["raw_response"]),
        ),
    )


def _parse_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)
