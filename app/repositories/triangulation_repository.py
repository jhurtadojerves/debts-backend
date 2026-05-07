import uuid

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.models.debt import Debt
from app.models.triangulation import Triangulation, TriangulationDebt, TriangulationVote
from app.repositories.base import BaseRepository


def _eager_load():
    return select(Triangulation).options(
        selectinload(Triangulation.proposed_by),
        selectinload(Triangulation.debts).options(
            selectinload(Debt.created_by), selectinload(Debt.counterparty)
        ),
        selectinload(Triangulation.votes).selectinload(TriangulationVote.voter),
    )


class TriangulationRepository(BaseRepository[Triangulation]):
    model = Triangulation

    async def get_with_relations(self, triangulation_id: uuid.UUID) -> Triangulation | None:
        return await self.db.scalar(_eager_load().where(Triangulation.id == triangulation_id))

    async def get_for_user(
        self, user_id: uuid.UUID, *, page: int = 1, page_size: int = 20
    ) -> tuple[list[Triangulation], int]:
        from sqlalchemy import func, select as sa_select

        participant_ids = (
            sa_select(Triangulation.id)
            .join(TriangulationDebt, TriangulationDebt.triangulation_id == Triangulation.id)
            .join(Debt, Debt.id == TriangulationDebt.debt_id)
            .where((Debt.created_by_id == user_id) | (Debt.counterparty_id == user_id))
            .distinct()
            .subquery()
        )
        q = _eager_load().where(Triangulation.id.in_(sa_select(participant_ids)))
        total = await self.db.scalar(sa_select(func.count()).select_from(q.subquery()))
        rows = (await self.db.scalars(q.offset((page - 1) * page_size).limit(page_size))).all()
        return list(rows), total or 0

    async def reload(self, triangulation_id: uuid.UUID) -> Triangulation:
        t = await self.db.scalar(_eager_load().where(Triangulation.id == triangulation_id))
        assert t is not None
        return t

    def add_debt_link(self, triangulation_id: uuid.UUID, debt_id: uuid.UUID) -> None:
        self.db.add(TriangulationDebt(triangulation_id=triangulation_id, debt_id=debt_id))

    def add_vote(self, vote: TriangulationVote) -> None:
        self.db.add(vote)
