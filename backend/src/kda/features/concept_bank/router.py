"""The HTTP boundary for the Concept Bank.

Built by the composition root and handed a reader, for the reason set out in the backward
tracing router: a slice must not import `kda.api` to find its dependencies. The reader is a
plain callable rather than a repository or a session, so nothing about how the bank is stored
reaches the HTTP layer.
"""

from collections.abc import Callable, Mapping
from typing import Annotated

from fastapi import APIRouter, Depends, status

from kda.domain import KnowledgeComponentId
from kda.features.concept_bank.bank import ConceptBankEntry
from kda.features.concept_bank.schemas import StudentMasteryResponse

BankReader = Callable[[str], Mapping[KnowledgeComponentId, ConceptBankEntry]]


def build_router(bank_provider: Callable[[], BankReader]) -> APIRouter:
    router = APIRouter(prefix="/students", tags=["concept-bank"])

    @router.get(
        "/{student_id}/mastery",
        response_model=StudentMasteryResponse,
        status_code=status.HTTP_200_OK,
        summary="What this learner has been assessed on, and how confidently",
    )
    def read_student_mastery(
        student_id: str,
        read: Annotated[BankReader, Depends(bank_provider)],
    ) -> StudentMasteryResponse:
        """A learner with no history is an empty list, not a 404.

        Not knowing anything about someone is an ordinary state for a diagnostic system on a
        first visit, and it is what the dashboard should render as "not yet assessed" rather
        than as an error.
        """
        return StudentMasteryResponse.of(student_id, read(student_id))

    return router
