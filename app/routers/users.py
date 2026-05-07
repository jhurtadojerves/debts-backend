from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.dependencies import get_current_user, get_user_repository
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.user import UpdateMeInput, UserMe

router = APIRouter()


@router.get("/me", response_model=UserMe)
async def get_me(current_user: Annotated[User, Depends(get_current_user)]):
    return current_user


@router.patch("/me", response_model=UserMe)
async def update_me(
    data: UpdateMeInput,
    current_user: Annotated[User, Depends(get_current_user)],
    user_repo: Annotated[UserRepository, Depends(get_user_repository)],
):
    if data.full_name is not None:
        current_user.full_name = data.full_name
    await user_repo.commit()
    await user_repo.refresh(current_user)
    return current_user
