from collections.abc import Iterable

from sqlalchemy import case, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from kda.domain import KnowledgeComponentId, Probability
from kda.features.backward_tracing import Evidence
from kda.features.concept_bank.bank import ConceptBankEntry
from kda.features.concept_bank.journey import Assessment, LearnerSummary
from kda.features.concept_bank.models import ConceptBankEntryRow, LearnerAssessmentRow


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

    def record_assessments(
        self,
        student_id: str,
        session_id: str,
        assessments: Iterable[Assessment],
    ) -> int:
        """Append this session's observations. Never updates, never deletes.

        Written alongside `upsert_all` rather than instead of it. The entry table answers
        where a learner stands and wants one row per component; this answers how they got
        there and wants one row per observation. Writing only the first would lose the
        history; writing only the second would make seeding priors a scan of everything the
        learner has ever done.
        """
        rows = [
            LearnerAssessmentRow(
                student_id=student_id,
                component_id=assessment.component,
                prior=assessment.prior.value,
                posterior=assessment.posterior.value,
                mastered=assessment.mastered,
                probes_served=assessment.probes_served,
                evidence=assessment.evidence.value,
                session_id=session_id,
                observed_at=assessment.observed_at,
            )
            for assessment in assessments
        ]
        if not rows:
            return 0
        self._session.add_all(rows)
        self._session.flush()
        return len(rows)

    def known_students(self) -> tuple[LearnerSummary, ...]:
        """Every learner the system has anything on, most recently seen first.

        Read from the bank rather than the history, because the bank is what exists for a
        learner assessed before the history log did. A learner with entries and no sessions
        still belongs in the list; leaving them out would hide people the system knows about.
        """
        entries = (
            select(
                ConceptBankEntryRow.student_id,
                func.count().label("assessed"),
                func.sum(case((ConceptBankEntryRow.mastered, 1), else_=0)).label("mastered"),
                func.max(ConceptBankEntryRow.confirmed_at).label("last_seen"),
            )
            .group_by(ConceptBankEntryRow.student_id)
            .subquery()
        )
        sessions = (
            select(
                LearnerAssessmentRow.student_id,
                func.count(func.distinct(LearnerAssessmentRow.session_id)).label("sessions"),
            )
            .group_by(LearnerAssessmentRow.student_id)
            .subquery()
        )

        rows = self._session.execute(
            select(
                entries.c.student_id,
                entries.c.assessed,
                entries.c.mastered,
                entries.c.last_seen,
                sessions.c.sessions,
            )
            .outerjoin(sessions, sessions.c.student_id == entries.c.student_id)
            .order_by(entries.c.last_seen.desc(), entries.c.student_id)
        ).all()

        return tuple(
            LearnerSummary(
                student_id=row.student_id,
                components_assessed=int(row.assessed),
                components_mastered=int(row.mastered or 0),
                sessions=int(row.sessions or 0),
                last_seen=row.last_seen,
            )
            for row in rows
        )

    def assessments_for(self, student_id: str) -> tuple[Assessment, ...]:
        rows = (
            self._session.execute(
                select(LearnerAssessmentRow)
                .where(LearnerAssessmentRow.student_id == student_id)
                .order_by(LearnerAssessmentRow.observed_at, LearnerAssessmentRow.id)
            )
            .scalars()
            .all()
        )
        return tuple(
            Assessment(
                component=KnowledgeComponentId(row.component_id),
                prior=Probability(row.prior),
                posterior=Probability(row.posterior),
                mastered=row.mastered,
                probes_served=row.probes_served,
                evidence=Evidence(row.evidence),
                session_id=row.session_id,
                observed_at=row.observed_at,
            )
            for row in rows
        )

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
