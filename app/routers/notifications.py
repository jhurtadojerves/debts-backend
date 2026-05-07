import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import get_current_user, get_notification_service
from app.models.user import User
from app.schemas.notification import NotificationSchema, PaginatedNotifications, UnreadCountResponse
from app.services.notification_service import NotificationService

router = APIRouter()


@router.get("", response_model=PaginatedNotifications)
async def list_notifications(
    current_user: Annotated[User, Depends(get_current_user)],
    svc: Annotated[NotificationService, Depends(get_notification_service)],
    is_read: bool | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    return await svc.list(current_user, is_read=is_read, page=page, page_size=page_size)


@router.get("/unread-count", response_model=UnreadCountResponse)
async def unread_count(
    current_user: Annotated[User, Depends(get_current_user)],
    svc: Annotated[NotificationService, Depends(get_notification_service)],
):
    return await svc.unread_count(current_user)


@router.post("/{notification_id}/read", response_model=NotificationSchema)
async def mark_read(
    notification_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    svc: Annotated[NotificationService, Depends(get_notification_service)],
):
    return await svc.mark_read(notification_id, current_user)


@router.post("/read-all")
async def mark_all_read(
    current_user: Annotated[User, Depends(get_current_user)],
    svc: Annotated[NotificationService, Depends(get_notification_service)],
):
    return await svc.mark_all_read(current_user)
