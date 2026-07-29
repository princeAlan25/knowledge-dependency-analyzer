import csv
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from kda.domain import KnowledgeComponentId
from kda.features.knowledge_graph.errors import (
    DuplicateKnowledgeComponentError,
    MalformedExerciseTableError,
)
from kda.features.knowledge_graph.graph import PrerequisiteEdge

EXERCISE_NAME_COLUMN = "name"
PREREQUISITE_COLUMN = "prerequisites"
TOPIC_COLUMN = "topic"
AREA_COLUMN = "area"

REQUIRED_COLUMNS = frozenset({EXERCISE_NAME_COLUMN, PREREQUISITE_COLUMN})

# The published column description calls this field "prerequisites" but documents it as "its
# prerequisite exercise (parent shown in its knowledge map)", singular. Exercise names
# themselves contain underscores (`multiplication_0.5`), so underscore cannot be the
# separator. Commas are the only delimiter that cannot occur inside an unquoted CSV field,
# so the field is split on commas and each fragment must resolve to a known exercise;
# anything that does not raises UnknownPrerequisiteError when the graph is built. A wrong
# assumption here therefore fails loudly instead of silently producing a truncated DAG.
PREREQUISITE_SEPARATOR = ","

_MISSING_MARKERS = frozenset({"", "null", "none", "nan"})


@dataclass(frozen=True, slots=True)
class JunyiExercise:
    component_id: KnowledgeComponentId
    prerequisites: tuple[KnowledgeComponentId, ...]
    topic: str | None
    area: str | None


@dataclass(frozen=True, slots=True)
class ExerciseTable:
    exercises: tuple[JunyiExercise, ...]

    @property
    def component_ids(self) -> tuple[KnowledgeComponentId, ...]:
        return tuple(exercise.component_id for exercise in self.exercises)

    def edges(self) -> tuple[PrerequisiteEdge, ...]:
        return tuple(
            PrerequisiteEdge(prerequisite=prerequisite, dependent=exercise.component_id)
            for exercise in self.exercises
            for prerequisite in exercise.prerequisites
        )


def read_exercise_table(path: Path) -> ExerciseTable:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return ExerciseTable(exercises=tuple(_parse_rows(handle_name=str(path), handle=handle)))


def _parse_rows(handle_name: str, handle: Iterator[str]) -> Iterator[JunyiExercise]:
    reader = csv.DictReader(handle)
    if reader.fieldnames is None:
        raise MalformedExerciseTableError(f"{handle_name} is empty")

    missing = REQUIRED_COLUMNS.difference(reader.fieldnames)
    if missing:
        raise MalformedExerciseTableError(
            f"{handle_name} is missing required column(s): {', '.join(sorted(missing))}"
        )

    seen: set[KnowledgeComponentId] = set()
    for row in reader:
        name = _clean(row.get(EXERCISE_NAME_COLUMN))
        if name is None:
            continue

        component_id = KnowledgeComponentId(name)
        if component_id in seen:
            raise DuplicateKnowledgeComponentError(component_id)
        seen.add(component_id)

        yield JunyiExercise(
            component_id=component_id,
            prerequisites=_parse_prerequisites(row.get(PREREQUISITE_COLUMN)),
            topic=_clean(row.get(TOPIC_COLUMN)),
            area=_clean(row.get(AREA_COLUMN)),
        )


def _parse_prerequisites(raw: str | None) -> tuple[KnowledgeComponentId, ...]:
    value = _clean(raw)
    if value is None:
        return ()

    names = [fragment.strip() for fragment in value.split(PREREQUISITE_SEPARATOR)]
    # dict.fromkeys rather than set(): a row listing the same prerequisite twice is
    # deduplicated without making edge order depend on set iteration.
    return tuple(dict.fromkeys(KnowledgeComponentId(name) for name in names if name))


def _clean(raw: str | None) -> str | None:
    if raw is None:
        return None
    value = raw.strip()
    if value.lower() in _MISSING_MARKERS:
        return None
    return value
