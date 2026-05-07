import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import get_current_user, get_triangulation_service
from app.models.user import User
from app.schemas.triangulation import (
    PaginatedTriangulations,
    ProposeTriangulationInput,
    TriangulationSchema,
    VoteInput,
)
from app.services.triangulation_service import TriangulationService

router = APIRouter()


@router.get("", response_model=PaginatedTriangulations)
async def list_triangulations(
    current_user: Annotated[User, Depends(get_current_user)],
    svc: Annotated[TriangulationService, Depends(get_triangulation_service)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    return await svc.get_triangulations(current_user, page=page, page_size=page_size)


@router.post("", response_model=TriangulationSchema, status_code=201)
async def propose_triangulation(
    data: ProposeTriangulationInput,
    current_user: Annotated[User, Depends(get_current_user)],
    svc: Annotated[TriangulationService, Depends(get_triangulation_service)],
):
    return await svc.propose(current_user, data.debt_ids)


@router.get("/{triangulation_id}", response_model=TriangulationSchema)
async def get_triangulation(
    triangulation_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    svc: Annotated[TriangulationService, Depends(get_triangulation_service)],
):
    return await svc.get_triangulation(triangulation_id, current_user)


@router.post("/{triangulation_id}/vote", response_model=TriangulationSchema)
async def vote(
    triangulation_id: uuid.UUID,
    data: VoteInput,
    current_user: Annotated[User, Depends(get_current_user)],
    svc: Annotated[TriangulationService, Depends(get_triangulation_service)],
):
    return await svc.vote(triangulation_id, current_user, data.vote)
