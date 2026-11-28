from datetime import datetime
from typing import Optional
from uuid import UUID
from zoneinfo import ZoneInfo
import asyncpg
from fastapi import Depends

from app.core.constants import compute_day_of_week
from app.core.database import get_optional_db_pool
from app.core.demo_store import demo_store
from app.measurements.repository import (
    MeasurementRepositoryProtocol,
    PostgresMeasurementRepository,
)
from app.measurements.schemas import CreateMeasurementRequest, MeasurementResponse

ISTANBUL_TZ = ZoneInfo("Europe/Istanbul")


class MeasurementTargetNotFoundError(Exception):
    """Raised when container_id does not exist."""


class MeasurementService:
    def __init__(self, repo: MeasurementRepositoryProtocol) -> None:
        self._repo = repo

    async def record_measurement(
        self,
        payload: CreateMeasurementRequest,
        raw_user_id: str,
    ) -> tuple[MeasurementResponse, UUID]:
        neighborhood_id = await self._repo.get_container_neighborhood_id(payload.container_id)
        if neighborhood_id is None:
            raise MeasurementTargetNotFoundError("Belirtilen konteyner (container_id) bulunamadı.")

        user_uuid: Optional[UUID] = None
        try:
            user_uuid = UUID(raw_user_id)
        except ValueError:
            user_uuid = None

        measured_at = datetime.now(ISTANBUL_TZ)
        day_of_week = compute_day_of_week(measured_at)
        assert payload.status_label is not None

        response = await self._repo.insert_fill_log(
            container_id=payload.container_id,
            user_id=user_uuid,
            fill_level=payload.fill_level,
            status_label=payload.status_label,
            note=payload.note,
            measured_at=measured_at,
            day_of_week=day_of_week,
        )
        return response, neighborhood_id

    async def invalidate_neighborhood_route_cache(self, neighborhood_id: UUID) -> None:
        await self._repo.clear_route_cache_for_neighborhood(neighborhood_id)


def get_measurement_service(
    pool: Optional[asyncpg.Pool] = Depends(get_optional_db_pool),
) -> MeasurementService:
    if pool is None:
        return MeasurementService(demo_store)
    return MeasurementService(PostgresMeasurementRepository(pool))
