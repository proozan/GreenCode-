from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.containers.schemas import ContainerListResponse
from app.containers.service import (
    ContainerService,
    InvalidBBoxError,
    get_container_service,
)
from app.core.security import AuthenticatedUser, get_current_user

router = APIRouter(prefix="/api/v1/containers", tags=["containers"])


@router.get("", response_model=ContainerListResponse)
async def list_containers(
    neighborhood_id: Optional[UUID] = Query(default=None),
    min_lat: Optional[float] = Query(default=None),
    min_lng: Optional[float] = Query(default=None),
    max_lat: Optional[float] = Query(default=None),
    max_lng: Optional[float] = Query(default=None),
    _user: AuthenticatedUser = Depends(get_current_user),
    service: ContainerService = Depends(get_container_service),
) -> ContainerListResponse:
    try:
        return await service.list_containers(
            neighborhood_id=neighborhood_id,
            min_lat=min_lat,
            min_lng=min_lng,
            max_lat=max_lat,
            max_lng=max_lng,
        )
    except InvalidBBoxError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
