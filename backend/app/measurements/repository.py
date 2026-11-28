from datetime import datetime
from typing import Optional, Protocol
from uuid import UUID
import asyncpg

from app.measurements.schemas import MeasurementResponse


class MeasurementRepositoryProtocol(Protocol):
    async def get_container_neighborhood_id(self, container_id: UUID) -> Optional[UUID]: ...

    async def insert_fill_log(
        self,
        container_id: UUID,
        user_id: Optional[UUID],
        fill_level: int,
        status_label: str,
        note: Optional[str],
        measured_at: datetime,
        day_of_week: int,
    ) -> MeasurementResponse: ...

    async def clear_route_cache_for_neighborhood(self, neighborhood_id: UUID) -> None: ...


class PostgresMeasurementRepository:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def get_container_neighborhood_id(self, container_id: UUID) -> Optional[UUID]:
        query = "SELECT neighborhood_id FROM public.containers WHERE id = $1"
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(query, container_id)
        return row["neighborhood_id"] if row else None

    async def insert_fill_log(
        self,
        container_id: UUID,
        user_id: Optional[UUID],
        fill_level: int,
        status_label: str,
        note: Optional[str],
        measured_at: datetime,
        day_of_week: int,
    ) -> MeasurementResponse:
        query = """
            INSERT INTO public.fill_logs (
                container_id, user_id, fill_level, status_label, note, measured_at, day_of_week
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            RETURNING id, container_id, fill_level, status_label, day_of_week, measured_at
        """
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                query,
                container_id,
                user_id,
                fill_level,
                status_label,
                note,
                measured_at,
                day_of_week,
            )

        return MeasurementResponse(
            id=row["id"],
            container_id=row["container_id"],
            fill_level=int(row["fill_level"]),
            status_label=row["status_label"],
            day_of_week=int(row["day_of_week"]),
            measured_at=row["measured_at"],
        )

    async def clear_route_cache_for_neighborhood(self, neighborhood_id: UUID) -> None:
        query = "DELETE FROM public.route_plans WHERE neighborhood_id = $1"
        async with self._pool.acquire() as conn:
            await conn.execute(query, neighborhood_id)
