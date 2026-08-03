from kda.domain import KnowledgeComponentId


class CurriculumAuthoringError(Exception):
    """A candidate curriculum could not be built, reviewed, or scored."""


class UnknownConceptError(CurriculumAuthoringError):
    def __init__(self, concept: KnowledgeComponentId, sub_domain: str) -> None:
        super().__init__(
            f"{concept!r} is not a concept in the {sub_domain!r} concept list. A proposal "
            "naming a concept outside the list cannot be reviewed against it, and accepting it "
            "would silently extend the sub-domain the study claims to cover."
        )
        self.concept = concept
        self.sub_domain = sub_domain


class UnknownSubDomainError(CurriculumAuthoringError):
    """Nothing has been imported under this sub-domain name.

    An ordinary lookup miss, not a fault in the data: distinct from `UnknownConceptError`,
    which means a proposal named a concept outside the list it was supposed to cover.
    """

    def __init__(self, sub_domain: str) -> None:
        super().__init__(
            f"no candidate curriculum has been imported for {sub_domain!r}. Import one with "
            "kda.features.curriculum_authoring.import_cli before reviewing it."
        )
        self.sub_domain = sub_domain


class SelfPrerequisiteError(CurriculumAuthoringError):
    def __init__(self, concept: KnowledgeComponentId) -> None:
        super().__init__(
            f"{concept!r} was proposed as its own prerequisite. This is meaningless rather "
            "than merely cyclic, so it is rejected at the boundary instead of being handed to "
            "cycle breaking."
        )
        self.concept = concept


class EmptyConceptListError(CurriculumAuthoringError):
    def __init__(self, source: str) -> None:
        super().__init__(
            f"{source} yielded no concepts. A sub-domain with nothing in it produces an empty "
            "candidate graph and an agreement statistic over zero decisions, both of which "
            "would look like results."
        )
        self.source = source


class NoReviewsError(CurriculumAuthoringError):
    def __init__(self, detail: str) -> None:
        super().__init__(
            f"{detail} There is no agreement statistic over an empty review, and reporting one "
            "as zero would be a fabricated number."
        )


class SingleReviewerError(CurriculumAuthoringError):
    def __init__(self, reviewer: str) -> None:
        super().__init__(
            f"Inter-rater agreement needs two reviewers; only {reviewer!r} has reviewed. Use "
            "model-expert agreement to report a single reviewer against the proposals."
        )
        self.reviewer = reviewer
