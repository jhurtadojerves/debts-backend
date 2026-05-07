import uuid
from typing import Generic, TypeVar

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.base import Base

T = TypeVar("T", bound=Base)


class BaseRepository(Generic[T]):
    model: type[T]

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_id(self, id: uuid.UUID) -> T | None:
        return await self.db.get(self.model, id)

    async def save(self, obj: T) -> T:
        self.db.add(obj)
        await self.db.flush()
        return obj

    async def flush(self) -> None:
        await self.db.flush()

    async def commit(self) -> None:
        await self.db.commit()

    async def refresh(self, obj: T, attribute_names: list[str] | None = None) -> None:
        await self.db.refresh(obj, attribute_names)
