from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class User(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(254), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(128), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    debts_created: Mapped[list["Debt"]] = relationship(  # noqa: F821
        "Debt", foreign_keys="Debt.created_by_id", back_populates="created_by"
    )
    debts_as_counterparty: Mapped[list["Debt"]] = relationship(  # noqa: F821
        "Debt", foreign_keys="Debt.counterparty_id", back_populates="counterparty"
    )
    notifications: Mapped[list["Notification"]] = relationship(  # noqa: F821
        "Notification", back_populates="recipient"
    )
