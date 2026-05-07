import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select, update

from app.models.notification import Notification
from app.repositories.base import BaseRepository


class NotificationRepository(BaseRepository[Notification]):
    model = Notification

    async def get_for_user(
        self,
        user_id: uuid.UUID,
        *,
        is_read: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Notification], int]:
        q = (
            select(Notification)
            .where(Notification.recipient_id == user_id)
            .order_by(Notification.created_at.desc())
        )
        if is_read is not None:
            q = q.where(Notification.is_read == is_read)

        total = await self.db.scalar(select(func.count()).select_from(q.subquery()))
        rows = (await self.db.scalars(q.offset((page - 1) * page_size).limit(page_size))).all()
        return list(rows), total or 0

    async def count_unread(self, user_id: uuid.UUID) -> int:
        count = await self.db.scalar(
            select(func.count()).where(
                Notification.recipient_id == user_id,
                Notification.is_read.is_(False),
            )
        )
        return count or 0

    async def mark_read(self, notification: Notification) -> Notification:
        notification.is_read = True
        notification.read_at = datetime.now(UTC)
        await self.db.flush()
        return notification

    async def mark_all_read(self, user_id: uuid.UUID) -> int:
        result = await self.db.execute(
            update(Notification)
            .where(Notification.recipient_id == user_id, Notification.is_read.is_(False))
            .values(is_read=True, read_at=datetime.now(UTC))
        )
        return result.rowcount

    def create(
        self,
        *,
        recipient_id: uuid.UUID,
        notification_type: str,
        title: str,
        message: str,
        related_debt_id: uuid.UUID | None = None,
        related_triangulation_id: uuid.UUID | None = None,
    ) -> Notification:
        notification = Notification(
            recipient_id=recipient_id,
            notification_type=notification_type,
            title=title,
            message=message,
            related_debt_id=related_debt_id,
            related_triangulation_id=related_triangulation_id,
        )
        self.db.add(notification)
        return notification
