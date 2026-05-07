from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.dependencies import get_auth_service
from app.schemas.auth import LoginInput, RefreshInput, RegisterInput, TokenResponse
from app.services.auth_service import AuthService

router = APIRouter()


@router.post("/register", response_model=TokenResponse, status_code=201)
async def register(data: RegisterInput, svc: Annotated[AuthService, Depends(get_auth_service)]):
    return await svc.register(data)


@router.post("/login", response_model=TokenResponse)
async def login(data: LoginInput, svc: Annotated[AuthService, Depends(get_auth_service)]):
    return await svc.authenticate(data)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(data: RefreshInput, svc: Annotated[AuthService, Depends(get_auth_service)]):
    return await svc.refresh(data)
