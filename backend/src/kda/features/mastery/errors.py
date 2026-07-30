from kda.domain import KnowledgeComponentId


class MasteryError(Exception):
    """A mastery estimate could not be produced, or could not be trusted."""


class MasteryBackendError(MasteryError):
    """The installed BKT implementation cannot be trusted to produce mastery estimates."""


class MasteryBackendUnavailableError(MasteryBackendError):
    def __init__(self, detail: str) -> None:
        super().__init__(f"pyBKT is not importable: {detail}")
        self.detail = detail


class BrokenMasteryBackendError(MasteryBackendError):
    def __init__(self, remediation: str) -> None:
        super().__init__(
            "The installed pyBKT build has no compiled E-step. Its pure-Python EM "
            "implementation guards the entire expectation step behind "
            '`if __name__ == "__main__"`, which never holds for an imported module, so '
            "every softcount stays zero and fitting yields a NaN prior with parameters "
            f"pinned at their bounds. Estimates from this build are meaningless. {remediation}"
        )
        self.remediation = remediation


class InsufficientOpportunitiesError(MasteryError):
    """Raised rather than fitting a component the data cannot support.

    A BKT fit on thin data returns four numbers that look exactly like a good fit. Refusing
    is the only way a caller can tell the difference.
    """

    def __init__(
        self,
        component: KnowledgeComponentId,
        students: int,
        qualifying_students: int,
        required_students: int,
        required_sequence: int,
    ) -> None:
        super().__init__(
            f"{component!r} cannot be fitted: {qualifying_students} student(s) have at least "
            f"{required_sequence} opportunities, against a floor of {required_students} "
            f"({students} student(s) attempted it at all). Fitting anyway would produce "
            "parameters indistinguishable from a good fit."
        )
        self.component = component
        self.students = students
        self.qualifying_students = qualifying_students
        self.required_students = required_students
        self.required_sequence = required_sequence


class UnknownKnowledgeComponentError(MasteryError):
    def __init__(self, component: KnowledgeComponentId) -> None:
        super().__init__(f"{component!r} has no attempt data in the log at all.")
        self.component = component


class DegenerateFitError(MasteryError):
    """The fit converged to parameters under which a correct answer disproves mastery."""

    def __init__(self, component: KnowledgeComponentId, guesses: float, slips: float) -> None:
        super().__init__(
            f"{component!r} fitted to guess={guesses:.4f} and slip={slips:.4f}, which sum to "
            f"{guesses + slips:.4f}. At or above 1.0 the model inverts: an unmastered guesser "
            "is likelier to answer correctly than a master is, so the posterior moves away "
            "from the truth and 'mastery' stops meaning mastery."
        )
        self.component = component
        self.guesses = guesses
        self.slips = slips
