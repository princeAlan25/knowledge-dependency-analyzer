"""Reading a sub-domain's concept list from a file supplied by a human.

Nothing in this repository invents curriculum content. The list comes from a syllabus, and the
file records which one in its own header, so a result can be traced back to the document it
describes rather than to a filename that may be renamed or moved.

Format is deliberately the simplest thing a lecturer can produce and check without tooling:

    # source: REB S1-S3 Mathematics syllabus, Unit 4 (Fractions), 2020 edition
    comparing fractions
    equivalent fractions
    adding fractions with like denominators

Blank lines are skipped and `#` introduces a comment. The first `# source:` line is the
citation; a file without one is rejected, because a concept list whose provenance is unknown
cannot support a claim about a curriculum.
"""

import re
from pathlib import Path

from kda.domain import KnowledgeComponentId
from kda.features.curriculum_authoring.errors import EmptyConceptListError
from kda.features.curriculum_authoring.proposals import ConceptList

SOURCE_PREFIX = "# source:"


def read_concept_list(path: Path, sub_domain: str) -> ConceptList:
    if not path.is_file():
        raise EmptyConceptListError(str(path))

    source = ""
    concepts: list[KnowledgeComponentId] = []
    seen: set[str] = set()

    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.lower().startswith(SOURCE_PREFIX):
            if not source:
                source = line[len(SOURCE_PREFIX) :].strip()
            continue
        if line.startswith("#"):
            continue

        identifier = normalise(line)
        # A repeated concept is a transcription slip rather than a decision, so it collapses
        # quietly. A genuine conflict would be two different names for one concept, which no
        # parser can detect and the lecturer's review is there to catch.
        if identifier in seen:
            continue
        seen.add(identifier)
        concepts.append(KnowledgeComponentId(identifier))

    if not source:
        raise EmptyConceptListError(
            f"{path} has no '# source:' line naming the syllabus it came from"
        )
    if not concepts:
        raise EmptyConceptListError(str(path))

    return ConceptList(sub_domain=sub_domain, source=source, concepts=tuple(concepts))


def normalise(name: str) -> KnowledgeComponentId:
    """A stable identifier from a human-written concept name.

    Lowercased, punctuation dropped, spaces to underscores - matching the shape of the Junyi
    exercise names already used as identifiers, so both graphs read the same way and one
    tracer walks either.
    """
    collapsed = re.sub(r"[^a-z0-9]+", "_", name.strip().lower())
    return KnowledgeComponentId(collapsed.strip("_"))
