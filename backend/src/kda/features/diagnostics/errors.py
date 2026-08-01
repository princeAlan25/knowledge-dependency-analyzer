from kda.domain import KnowledgeComponentId


class DiagnosticError(Exception):
    """A diagnostic session could not be served or continued."""


class NoProbesAvailableError(DiagnosticError):
    """The component has no unseen attempt to serve as a probe.

    Distinct from a component with no data at all: this one has been exhausted for this
    learner, which is a reason to stop asking rather than a reason to distrust the graph.
    """

    def __init__(self, component: KnowledgeComponentId, served: int) -> None:
        super().__init__(
            f"No probe remains for {component!r} after serving {served}. The component's "
            "held-out attempts are exhausted for this session."
        )
        self.component = component
        self.served = served
