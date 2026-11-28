from typing import Optional
from uuid import UUID
import asyncpg
from fastapi import Depends

from app.containers.repository import (
    ContainerConflictError,
    ContainerNotFoundError,
    ContainerRepositoryProtocol,
    PostgresContainerRepository,
)
from app.containers.schemas import ContainerItem, ContainerListResponse, CreateContainerRequest
from app.core.database import get_optional_db_pool
from app.core.demo_store import demo_store


class InvalidBBoxError(ValueError):
    """Raised when bounding box parameters are incomplete or inverted."""


class ContainerService:
    def __init__(self, repo: ContainerRepositoryProtocol) -> None:
        self._repo = repo

    async def list_containers(
        self,
        neighborhood_id: Optional[UUID] = None,
        min_lat: Optional[float] = None,
        min_lng: Optional[float] = None,
        max_lat: Optional[float] = None,
        max_lng: Optional[float] = None,
    ) -> ContainerListResponse:
        bbox_values = (min_lat, min_lng, max_lat, max_lng)
        provided_count = sum(v is not None for v in bbox_values)

        bbox: Optional[tuple[float, float, float, float]] = None
        if provided_count not in (0, 4):
            raise InvalidBBoxError(
                "Harita sınırı (bbox) filtresi için min_lat, min_lng, max_lat ve max_lng birlikte gönderilmelidir."
            )
        if provided_count == 4:
            assert min_lat is not None and min_lng is not None and max_lat is not None and max_lng is not None
            if not (-90.0 <= min_lat <= 90.0 and -90.0 <= max_lat <= 90.0):
                raise InvalidBBoxError("Enlem (lat) değerleri -90 ile 90 arasında olmalıdır.")
            if not (-180.0 <= min_lng <= 180.0 and -180.0 <= max_lng <= 180.0):
                raise InvalidBBoxError("Boylam (lng) değerleri -180 ile 180 arasında olmalıdır.")
            if min_lat > max_lat or min_lng > max_lng:
                raise InvalidBBoxError("min_lat <= max_lat ve min_lng <= max_lng olmalıdır.")
            bbox = (min_lat, min_lng, max_lat, max_lng)

        items = await self._repo.list_containers(neighborhood_id=neighborhood_id, bbox=bbox)
        return ContainerListResponse(containers=items)

    async def create_container(self, payload: CreateContainerRequest) -> ContainerItem:
        return await self._repo.create_container(
            neighborhood_id=payload.neighborhood_id,
            code=payload.code,
            lat=payload.lat,
            lng=payload.lng,
            capacity_liters=payload.capacity_liters,
        )


def get_container_service(
    pool: Optional[asyncpg.Pool] = Depends(get_optional_db_pool),
) -> ContainerService:
    if pool is None:
        return ContainerService(demo_store)
    return ContainerService(PostgresContainerRepository(pool))


__all__ = [
    "ContainerConflictError",
    "ContainerNotFoundError",
    "ContainerService",
    "InvalidBBoxError",
    "get_container_service",
]
