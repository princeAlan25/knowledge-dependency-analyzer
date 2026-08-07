from kda.domain import KnowledgeComponentId


class LearnerRegistryError(Exception):
    """A learner could not be registered, found, or given evidence."""


class InvalidLearnerCodeError(LearnerRegistryError):
    def __init__(self, raw: str, reason: str) -> None:
        super().__init__(f"{raw!r} is not a usable learner code: {reason}.")
        self.raw = raw
        self.reason = reason


class LearnerCodeInUseError(LearnerRegistryError):
    """Something already answers to this code.

    Raised for an already-registered learner and, importantly, for a code that already carries
    Concept Bank entries without being registered — the dataset's own learners are in that
    state. Registering over one would silently merge a real person's record with a dataset
    learner's, and every posterior afterwards would be computed from both.
    """

    def __init__(self, code: str, reason: str) -> None:
        super().__init__(
            f"{code!r} is already in use: {reason}. Choose a code that nothing else answers to."
        )
        self.code = code
        self.reason = reason


class UnknownLearnerError(LearnerRegistryError):
    def __init__(self, code: str) -> None:
        super().__init__(
            f"no learner is registered under {code!r}. Register them before recording "
            "attempts, so evidence cannot accumulate against a learner nobody enrolled."
        )
        self.code = code


class EmptyAttemptSequenceError(LearnerRegistryError):
    def __init__(self, component: KnowledgeComponentId) -> None:
        super().__init__(
            f"no outcomes were given for {component!r}. A concept recorded with no attempts "
            "would create a session that observed nothing, which then appears in the "
            "learner's history as a sitting that happened and taught nobody anything."
        )
        self.component = component


class UnknownComponentError(LearnerRegistryError):
    """An outcome was recorded against a concept the graph does not contain.

    Checked before writing rather than left to the foreign key. The constraint does catch it,
    but as an IntegrityError surfacing to the caller as a 500 with a database traceback, which
    tells a teacher who mistyped a concept name nothing at all. This names the concept and
    says what to do about it.
    """

    def __init__(self, component: KnowledgeComponentId) -> None:
        super().__init__(
            f"{component!r} is not a concept in the ingested graph, so nothing can be "
            "recorded against it. Check the spelling against the concept list; the graph "
            "keeps the dataset's own identifiers, including its typos."
        )
        self.component = component


class InvalidMarkError(LearnerRegistryError):
    def __init__(self, component: KnowledgeComponentId, reason: str) -> None:
        super().__init__(f"the mark for {component!r} is not usable: {reason}.")
        self.component = component
        self.reason = reason


class NoRecordedEvidenceError(LearnerRegistryError):
    """A diagnosis was asked for on a learner nobody has recorded anything about.

    Distinct from an unknown learner: this one is enrolled, and the honest answer is that the
    system has nothing to go on rather than that it estimated something from nothing.
    """

    def __init__(self, code: str) -> None:
        super().__init__(
            f"{code!r} has no recorded attempts. Record what they answered before running a "
            "diagnosis; a walk with no evidence returns population priors dressed up as a "
            "result about this learner."
        )
        self.code = code
