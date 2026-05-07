import uuid
from datetime import datetime

from pydantic import BaseModel


class NotificationSchema(BaseModel):
    id: uuid.UUID
    notification_type: str
    title: str
    message: str
    related_debt_id: uuid.UUID | None
    related_triangulation_id: uuid.UUID | None
    is_read: bool
    read_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class UnreadCountResponse(BaseModel):
    unread_count: int


class PaginatedNotifications(BaseModel):
    items: list[NotificationSchema]
    total: int
    page: int
    page_size: int
