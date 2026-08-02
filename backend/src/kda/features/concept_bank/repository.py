from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from kda.domain import KnowledgeComponentId, Probability
from kda.features.backward_tracing import Evidence
from kda.features.concept_bank.bank import ConceptBankEntry
from kda.features.concept_bank.models import ConceptBankEntryRow


class SqlAlchemyConceptBankRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def upsert_all(self, entries: Iterable[ConceptBankEntry]) -> None:
        """A later session supersedes an earlier one's verdict, and adds to its evidence count.

        Upsert rather than insert, because a learner returning to a component they were
        already assessed at should end with one record of where they now stand, not two.

        The verdict fields are replaced and `probes_served` is not: entries arrive holding
        what one session served, and the stored value is the running total across every
        session. That total is the offset `ReplayProbeSource` starts from, so replacing it
        would let the next session re-serve attempts the last one already used.
        """
        rows = [
            {
                "student_id": entry.student_id,
                "component_id": entry.component,
                "posterior": entry.posterior.value,
                "mastered": entry.mastered,
                "probes_served": entry.probes_served,
                "evidence": entry.evidence.value,
                "confirmed_at": entry.confirmed_at,
            }
            for entry in entries
        ]
        if not rows:
            return

        statement = insert(ConceptBankEntryRow).values(rows)
        self._session.execute(
            statement.on_conflict_do_update(
                index_elements=["student_id", "component_id"],
                set_={
                    "posterior": statement.excluded.posterior,
                    "mastered": statement.excluded.mastered,
                    "probes_served": (
                        ConceptBankEntryRow.probes_served + statement.excluded.probes_served
                    ),
                    "evidence": statement.excluded.evidence,
                    "confirmed_at": statement.excluded.confirmed_at,
                },
            )
        )
        self._session.flush()

    def for_student(self, student_id: str) -> dict[KnowledgeComponentId, ConceptBankEntry]:
        rows = (
            self._session.execute(
                select(ConceptBankEntryRow).where(ConceptBankEntryRow.student_id == student_id)
            )
            .scalars()
            .all()
        )
        return {KnowledgeComponentId(row.component_id): _to_entry(row) for row in rows}


def _to_entry(row: ConceptBankEntryRow) -> ConceptBankEntry:
    return ConceptBankEntry(
        student_id=row.student_id,
        component=KnowledgeComponentId(row.component_id),
        posterior=Probability(row.posterior),
        mastered=row.mastered,
        probes_served=row.probes_served,
        evidence=Evidence(row.evidence),
        confirmed_at=row.confirmed_at,
    )
