"""Ask a language model about every unanswered pair, appending answers as they arrive.

    export KDA_LLM_API_KEY=...
    export KDA_LLM_MODEL=...
    uv run --project backend python -m kda.features.curriculum_authoring.generate_cli \\
        --concepts ../docs/curriculum/linear-equations-s1-s2.txt \\
        --proposals ../docs/curriculum/linear-equations-proposals.jsonl \\
        --sub-domain linear_equations

Resumable by design, and it will need to be. A sub-domain of 26 concepts is 650 ordered pairs,
and a free tier will rate-limit long before that. Every answer is appended to the file the
moment it arrives, and a re-run asks only what is still missing, so an interrupted sweep costs
nothing already paid for.

`--limit` asks for at most N pairs and stops, which is how to try a handful before committing
to the whole sub-domain.

Nothing here writes to the database. The file is the record; `import_cli` loads it when the
sweep is far enough along to be worth reviewing.
"""

import argparse
import sys
from pathlib import Path

import structlog

from kda.features.curriculum_authoring.concepts import read_concept_list
from kda.features.curriculum_authoring.errors import CurriculumAuthoringError
from kda.features.curriculum_authoring.llm import (
    PROMPT_VERSION,
    LanguageModelProposer,
    build_client,
)
from kda.features.curriculum_authoring.recorded import RecordedProposer, write_proposal
from kda.platform.config import get_settings
from kda.platform.logging import configure_logging

logger = structlog.get_logger(__name__)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--concepts", type=Path, required=True)
    parser.add_argument("--proposals", type=Path, required=True)
    parser.add_argument("--sub-domain", required=True)
    parser.add_argument("--limit", type=int, default=None, help="ask at most this many pairs")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="report what would be asked, and ask nothing",
    )
    arguments = parser.parse_args(argv)

    configure_logging(force_console=True)
    settings = get_settings()

    try:
        concepts = read_concept_list(arguments.concepts, arguments.sub_domain)
    except CurriculumAuthoringError as error:
        sys.stderr.write(f"{error}\n")
        return 2

    pairs = concepts.ordered_pairs()
    already = RecordedProposer.from_file(arguments.proposals)
    outstanding = already.missing(pairs)
    if arguments.limit is not None:
        outstanding = outstanding[: arguments.limit]

    sys.stdout.write(
        f"{len(concepts)} concept(s), {len(pairs)} ordered pair(s), "
        f"{len(already)} already answered, {len(outstanding)} to ask now\n"
    )
    if arguments.dry_run or not outstanding:
        return 0

    try:
        client = build_client(
            base_url=settings.llm_base_url,
            api_key=settings.llm_api_key.get_secret_value(),
            timeout_seconds=settings.llm_timeout_seconds,
        )
    except CurriculumAuthoringError as error:
        sys.stderr.write(f"{error}\n")
        return 2

    proposer = LanguageModelProposer(
        client=client,
        model=settings.llm_model,
        sub_domain=arguments.sub_domain,
        display_names=_display_names(arguments.concepts),
        temperature=settings.llm_temperature,
        max_attempts=settings.llm_max_attempts,
    )

    arguments.proposals.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    try:
        # Appended and flushed one at a time, so a run killed at any point keeps every answer
        # it has already paid for. Same reasoning as the fit checkpoint in the mastery slice.
        with arguments.proposals.open("a", encoding="utf-8") as handle:
            for proposal in proposer.propose(outstanding):
                write_proposal(handle, proposal)
                written += 1
                if written % 25 == 0:
                    logger.info("generation_progress", asked=written, of=len(outstanding))
    except CurriculumAuthoringError as error:
        sys.stderr.write(f"\n{error}\n")
        sys.stdout.write(f"{written} answer(s) were written before this stopped, and are kept.\n")
        return 1
    finally:
        client.close()

    sys.stdout.write(
        f"wrote {written} answer(s) to {arguments.proposals} "
        f"using {settings.llm_model} at temperature {settings.llm_temperature} "
        f"with prompt {PROMPT_VERSION}\n"
    )
    if proposer.unparseable:
        sys.stdout.write(
            f"{proposer.unparseable} answer(s) could not be read and were not recorded. "
            "Nothing was guessed; those pairs stay unanswered and a re-run retries them.\n"
        )
    return 0


def _display_names(path: Path) -> dict[str, str]:
    """The model is shown the syllabus wording, not the underscored identifier."""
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
