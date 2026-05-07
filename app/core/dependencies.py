from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import decode_token
from app.repositories.debt_repository import DebtRepository
from app.repositories.notification_repository import NotificationRepository
from app.repositories.triangulation_repository import TriangulationRepository
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthService
from app.services.debt_service import DebtService
from app.services.notification_service import NotificationService
from app.services.triangulation_service import TriangulationService

_bearer = HTTPBearer()


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(_bearer)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    from app.models.user import User

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_token(credentials.credentials)
        if payload.get("type") != "access":
            raise credentials_exception
        user_id = UUID(payload["sub"])
    except (ValueError, KeyError):
        raise credentials_exception

    user = await db.get(User, user_id)
    if not user or not user.is_active:
        raise credentials_exception
    return user


def get_user_repository(db: Annotated[AsyncSession, Depends(get_db)]) -> UserRepository:
    return UserRepository(db)


def get_debt_repository(db: Annotated[AsyncSession, Depends(get_db)]) -> DebtRepository:
    return DebtRepository(db)


def get_notification_repository(db: Annotated[AsyncSession, Depends(get_db)]) -> NotificationRepository:
    return NotificationRepository(db)


def get_triangulation_repository(db: Annotated[AsyncSession, Depends(get_db)]) -> TriangulationRepository:
    return TriangulationRepository(db)


def get_auth_service(
    user_repo: Annotated[UserRepository, Depends(get_user_repository)],
) -> AuthService:
    return AuthService(user_repo)


def get_debt_service(
    debt_repo: Annotated[DebtRepository, Depends(get_debt_repository)],
    user_repo: Annotated[UserRepository, Depends(get_user_repository)],
    notif_repo: Annotated[NotificationRepository, Depends(get_notification_repository)],
) -> DebtService:
    return DebtService(debt_repo, user_repo, notif_repo)


def get_notification_service(
    notif_repo: Annotated[NotificationRepository, Depends(get_notification_repository)],
) -> NotificationService:
    return NotificationService(notif_repo)


def get_triangulation_service(
    tri_repo: Annotated[TriangulationRepository, Depends(get_triangulation_repository)],
    notif_repo: Annotated[NotificationRepository, Depends(get_notification_repository)],
) -> TriangulationService:
    return TriangulationService(tri_repo, notif_repo)
