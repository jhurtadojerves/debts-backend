import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.models.debt import Debt
from app.repositories.base import BaseRepository


class DebtRepository(BaseRepository[Debt]):
    model = Debt

    def _base_query(self, user_id: uuid.UUID):
        return (
            select(Debt)
            .where((Debt.created_by_id == user_id) | (Debt.counterparty_id == user_id))
            .options(selectinload(Debt.created_by), selectinload(Debt.counterparty))
        )

    async def get_accessible(
        self,
        user_id: uuid.UUID,
        *,
        direction: str | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Debt], int]:
        q = self._base_query(user_id)
        if direction:
            q = q.where(Debt.direction == direction)
        if status:
            q = q.where(Debt.status == status)

        total = await self.db.scalar(select(func.count()).select_from(q.subquery()))
        rows = (await self.db.scalars(q.offset((page - 1) * page_size).limit(page_size))).all()
        return list(rows), total or 0

    async def get_for_user(self, debt_id: uuid.UUID, user_id: uuid.UUID) -> Debt | None:
        return await self.db.scalar(self._base_query(user_id).where(Debt.id == debt_id))

    async def get_with_relations(self, debt_id: uuid.UUID) -> Debt | None:
        return await self.db.scalar(
            select(Debt)
            .where(Debt.id == debt_id)
            .options(selectinload(Debt.created_by), selectinload(Debt.counterparty))
        )

    async def get_many_by_ids(self, ids: list[uuid.UUID]) -> list[Debt]:
        rows = await self.db.scalars(
            select(Debt)
            .where(Debt.id.in_(ids))
            .options(selectinload(Debt.created_by), selectinload(Debt.counterparty))
        )
        return list(rows.all())
