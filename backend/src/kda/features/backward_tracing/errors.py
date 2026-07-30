from kda.domain import KnowledgeComponentId


class BackwardTracingError(Exception):
    """The diagnostic walk could not be completed."""


class UnknownStartComponentError(BackwardTracingError):
    def __init__(self, component: KnowledgeComponentId) -> None:
        super().__init__(
            f"Cannot trace from {component!r}: it is not a component of the prerequisite graph."
        )
        self.component = component


class TraceDepthExceededError(BackwardTracingError):
    """A guard against a walk that never ends, which on a valid DAG should be unreachable.

    The graph is validated acyclic at construction, so exceeding the bound means either the
    graph in use was not built through PrerequisiteGraph or the bound is set below the depth
    the data genuinely needs. Both are worth failing loudly for.
    """

    def __init__(self, start: KnowledgeComponentId, limit: int, visited: int) -> None:
        super().__init__(
            f"Tracing from {start!r} exceeded the depth limit of {limit} after visiting "
            f"{visited} component(s). The graph is validated acyclic, so this means the limit "
            "is too low for the data or the graph was not built through PrerequisiteGraph."
        )
        self.start = start
        self.limit = limit
        self.visited = visited
