import uuid
from datetime import datetime

from fastapi import HTTPException, status

from app.models.user import User
from app.repositories.notification_repository import NotificationRepository
from app.schemas.notification import NotificationSchema, PaginatedNotifications, UnreadCountResponse


class NotificationService:
    def __init__(self, notif_repo: NotificationRepository) -> None:
        self.notif_repo = notif_repo

    async def list(
        self,
        current_user: User,
        *,
        is_read: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedNotifications:
        notifications, total = await self.notif_repo.get_for_user(
            current_user.id, is_read=is_read, page=page, page_size=page_size
        )
        return PaginatedNotifications(items=notifications, total=total, page=page, page_size=page_size)

    async def unread_count(self, current_user: User) -> UnreadCountResponse:
        count = await self.notif_repo.count_unread(current_user.id)
        return UnreadCountResponse(unread_count=count)

    async def mark_read(self, notification_id: uuid.UUID, current_user: User) -> NotificationSchema:
        notification = await self.notif_repo.get_by_id(notification_id)
        if not notification or notification.recipient_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")

        await self.notif_repo.mark_read(notification)
        await self.notif_repo.commit()
        await self.notif_repo.refresh(notification)
        return NotificationSchema.model_validate(notification)

    async def mark_all_read(self, current_user: User) -> dict:
        updated = await self.notif_repo.mark_all_read(current_user.id)
        await self.notif_repo.commit()
        return {"updated": updated}
