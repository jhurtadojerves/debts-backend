import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status

from app.models.debt import Debt
from app.models.user import User
from app.repositories.debt_repository import DebtRepository
from app.repositories.notification_repository import NotificationRepository
from app.repositories.user_repository import UserRepository
from app.schemas.debt import CreateDebtInput, DebtSchema, PaginatedDebts


def _to_schema(debt: Debt, current_user_id: uuid.UUID) -> DebtSchema:
    can_confirm = (
        debt.status == "pending"
        and debt.counterparty_id == current_user_id
        and debt.created_by_id != current_user_id
    )
    return DebtSchema(
        id=debt.id,
        created_by=debt.created_by,
        counterparty_email=debt.counterparty_email,
        counterparty=debt.counterparty,
        direction=debt.direction,
        amount=debt.amount,
        currency=debt.currency,
        description=debt.description,
        status=debt.status,
        confirmed_at=debt.confirmed_at,
        can_confirm=can_confirm,
        created_at=debt.created_at,
        updated_at=debt.updated_at,
    )


class DebtService:
    def __init__(
        self,
        debt_repo: DebtRepository,
        user_repo: UserRepository,
        notif_repo: NotificationRepository,
    ) -> None:
        self.debt_repo = debt_repo
        self.user_repo = user_repo
        self.notif_repo = notif_repo

    async def get_debts(
        self,
        current_user: User,
        *,
        direction: str | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedDebts:
        debts, total = await self.debt_repo.get_accessible(
            current_user.id, direction=direction, status=status, page=page, page_size=page_size
        )
        return PaginatedDebts(
            items=[_to_schema(d, current_user.id) for d in debts],
            total=total,
            page=page,
            page_size=page_size,
        )

    async def get_debt(self, debt_id: uuid.UUID, current_user: User) -> DebtSchema:
        debt = await self.debt_repo.get_for_user(debt_id, current_user.id)
        if not debt:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Debt not found")
        return _to_schema(debt, current_user.id)

    async def create_debt(self, current_user: User, data: CreateDebtInput) -> DebtSchema:
        counterparty = await self.user_repo.get_by_email(str(data.counterparty_email))

        debt = Debt(
            created_by_id=current_user.id,
            counterparty_email=str(data.counterparty_email),
            counterparty_id=counterparty.id if counterparty else None,
            direction=data.direction,
            amount=data.amount,
            currency=data.currency,
            description=data.description,
        )
        await self.debt_repo.save(debt)

        if counterparty:
            direction_text = "you owe them" if data.direction == "they_owe_me" else "they owe you"
            self.notif_repo.create(
                recipient_id=counterparty.id,
                notification_type="debt_created",
                title="New debt recorded",
                message=f"{current_user.full_name} recorded that {direction_text} {data.amount} {data.currency}.",
                related_debt_id=debt.id,
            )

        await self.debt_repo.commit()
        await self.debt_repo.refresh(debt, ["created_by", "counterparty"])
        return _to_schema(debt, current_user.id)

    async def confirm_debt(self, debt_id: uuid.UUID, current_user: User) -> DebtSchema:
        debt = await self.debt_repo.get_with_relations(debt_id)
        if not debt:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Debt not found")
        if debt.counterparty_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your debt to confirm")
        if debt.status != "pending":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Debt is not pending")

        debt.status = "confirmed"
        debt.confirmed_at = datetime.now(UTC)
        self.notif_repo.create(
            recipient_id=debt.created_by_id,
            notification_type="debt_confirmed",
            title="Debt confirmed",
            message=f"{current_user.full_name} confirmed the debt of {debt.amount} {debt.currency}.",
            related_debt_id=debt.id,
        )

        await self.debt_repo.commit()
        await self.debt_repo.refresh(debt)
        return _to_schema(debt, current_user.id)

    async def settle_debt(self, debt_id: uuid.UUID, current_user: User) -> DebtSchema:
        debt = await self.debt_repo.get_with_relations(debt_id)
        if not debt:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Debt not found")

        is_participant = debt.created_by_id == current_user.id or debt.counterparty_id == current_user.id
        if not is_participant:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a participant")
        if debt.status == "settled":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Already settled")

        debt.status = "settled"
        await self.debt_repo.commit()
        await self.debt_repo.refresh(debt)
        return _to_schema(debt, current_user.id)
