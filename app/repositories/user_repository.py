import uuid

from sqlalchemy import select, update

from app.models.debt import Debt
from app.models.user import User
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    model = User

    async def get_by_email(self, email: str) -> User | None:
        return await self.db.scalar(select(User).where(User.email == email))

    async def backfill_counterparty(self, email: str, user_id: uuid.UUID) -> None:
        await self.db.execute(
            update(Debt)
            .where(Debt.counterparty_email == email, Debt.counterparty_id.is_(None))
            .values(counterparty_id=user_id)
        )
