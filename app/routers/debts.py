import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import get_current_user, get_debt_service
from app.models.user import User
from app.schemas.debt import CreateDebtInput, DebtSchema, PaginatedDebts
from app.services.debt_service import DebtService

router = APIRouter()


@router.get("", response_model=PaginatedDebts)
async def list_debts(
    current_user: Annotated[User, Depends(get_current_user)],
    svc: Annotated[DebtService, Depends(get_debt_service)],
    direction: str | None = Query(None),
    status: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    return await svc.get_debts(current_user, direction=direction, status=status, page=page, page_size=page_size)


@router.post("", response_model=DebtSchema, status_code=201)
async def create_debt(
    data: CreateDebtInput,
    current_user: Annotated[User, Depends(get_current_user)],
    svc: Annotated[DebtService, Depends(get_debt_service)],
):
    return await svc.create_debt(current_user, data)


@router.get("/{debt_id}", response_model=DebtSchema)
async def get_debt(
    debt_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    svc: Annotated[DebtService, Depends(get_debt_service)],
):
    return await svc.get_debt(debt_id, current_user)


@router.post("/{debt_id}/confirm", response_model=DebtSchema)
async def confirm_debt(
    debt_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    svc: Annotated[DebtService, Depends(get_debt_service)],
):
    return await svc.confirm_debt(debt_id, current_user)


@router.patch("/{debt_id}/settle", response_model=DebtSchema)
async def settle_debt(
    debt_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    svc: Annotated[DebtService, Depends(get_debt_service)],
):
    return await svc.settle_debt(debt_id, current_user)
