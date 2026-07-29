from collections.abc import Sequence

from kda.domain import KnowledgeComponentId


class KnowledgeGraphError(Exception):
    """The prerequisite structure could not be built or is not usable as a DAG."""


class CyclicPrerequisiteError(KnowledgeGraphError):
    def __init__(self, cycle: Sequence[KnowledgeComponentId]) -> None:
        rendered = " -> ".join(cycle)
        super().__init__(
            f"The prerequisite relation contains a cycle: {rendered}. Backward tracing "
            "assumes a partial order over components and would not terminate on this input."
        )
        self.cycle = tuple(cycle)


class UnknownPrerequisiteError(KnowledgeGraphError):
    def __init__(self, dependent: KnowledgeComponentId, missing: KnowledgeComponentId) -> None:
        super().__init__(
            f"Exercise {dependent!r} declares prerequisite {missing!r}, which is not a row in "
            "the exercise table. Either the table is incomplete or the prerequisite field was "
            "split on the wrong delimiter."
        )
        self.dependent = dependent
        self.missing = missing


class DuplicateKnowledgeComponentError(KnowledgeGraphError):
    def __init__(self, component: KnowledgeComponentId) -> None:
        super().__init__(
            f"Exercise {component!r} appears more than once in the exercise table. The name is "
            "used as the primary key, so the rows cannot be distinguished."
        )
        self.component = component


class MalformedExerciseTableError(KnowledgeGraphError):
    def __init__(self, detail: str) -> None:
        super().__init__(f"The Junyi exercise table could not be parsed: {detail}")
        self.detail = detail
