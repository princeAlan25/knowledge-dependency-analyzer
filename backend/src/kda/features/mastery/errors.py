class MasteryBackendError(Exception):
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
