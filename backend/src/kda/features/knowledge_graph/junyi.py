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

# "N/A" is used for topic and area on retired exercises in the published table.
_MISSING_MARKERS = frozenset({"", "null", "none", "nan", "n/a"})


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

    # The published table repeats two retired exercises verbatim apart from creation_date,
    # which is not read here. A repeat that agrees on everything the graph uses is an export
    # artifact and is collapsed; one that disagrees is a genuine key collision and raises,
    # because silently picking a winner would change the graph on an arbitrary basis.
    seen: dict[KnowledgeComponentId, JunyiExercise] = {}
    for row in reader:
        name = _clean(row.get(EXERCISE_NAME_COLUMN))
        if name is None:
            continue

        component_id = KnowledgeComponentId(name)
        exercise = JunyiExercise(
            component_id=component_id,
            prerequisites=_parse_prerequisites(row.get(PREREQUISITE_COLUMN)),
            topic=_clean(row.get(TOPIC_COLUMN)),
            area=_clean(row.get(AREA_COLUMN)),
        )

        previous = seen.get(component_id)
        if previous is not None:
            if previous != exercise:
                raise DuplicateKnowledgeComponentError(component_id)
            continue

        seen[component_id] = exercise
        yield exercise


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
