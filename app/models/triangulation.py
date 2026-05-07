import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class TriangulationDebt(Base):
    """Tabla M2M entre triangulaciones y deudas."""

    __tablename__ = "triangulation_debts"

    triangulation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("triangulations.id", ondelete="CASCADE"), primary_key=True
    )
    debt_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("debts.id", ondelete="CASCADE"), primary_key=True
    )


class TriangulationVote(UUIDMixin, Base):
    """Voto individual de un participante."""

    __tablename__ = "triangulation_votes"
    __table_args__ = (UniqueConstraint("triangulation_id", "voter_id"),)

    triangulation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("triangulations.id", ondelete="CASCADE"), nullable=False
    )
    voter_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    vote: Mapped[str] = mapped_column(String(10), nullable=False)  # agree | reject
    voted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    triangulation: Mapped["Triangulation"] = relationship("Triangulation", back_populates="votes")
    voter: Mapped["User"] = relationship("User")  # noqa: F821


class Triangulation(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "triangulations"

    proposed_by_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    # pending → agreed | rejected → settled
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")

    # [{from_id, from_email, to_id, to_email, amount, currency}]
    net_settlement: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    proposed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    settled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    proposed_by: Mapped["User"] = relationship("User", foreign_keys=[proposed_by_id])  # noqa: F821
    debts: Mapped[list["Debt"]] = relationship(  # noqa: F821
        "Debt", secondary="triangulation_debts"
    )
    votes: Mapped[list[TriangulationVote]] = relationship(
        "TriangulationVote", back_populates="triangulation"
    )
