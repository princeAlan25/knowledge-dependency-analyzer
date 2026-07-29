from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from kda.platform.database import Base


class KnowledgeComponentRow(Base):
    __tablename__ = "knowledge_component"

    # The Junyi exercise name is the natural key; see kda.domain.knowledge_component.
    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    topic: Mapped[str | None] = mapped_column(String(128))
    area: Mapped[str | None] = mapped_column(String(128))


class PrerequisiteEdgeRow(Base):
    __tablename__ = "prerequisite_edge"
    __table_args__ = (
        UniqueConstraint("prerequisite_id", "dependent_id", name="uq_prerequisite_edge"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    prerequisite_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_component.id", ondelete="CASCADE"), index=True
    )
    dependent_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_component.id", ondelete="CASCADE"), index=True
    )
