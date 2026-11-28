from typing import Optional, Protocol
from uuid import UUID
import asyncpg

from app.containers.schemas import ContainerItem


class ContainerConflictError(Exception):
    """Raised when container code already exists."""


class ContainerNotFoundError(Exception):
    """Raised when referenced neighborhood does not exist."""


class ContainerRepositoryProtocol(Protocol):
    async def list_containers(
        self,
        neighborhood_id: Optional[UUID] = None,
        bbox: Optional[tuple[float, float, float, float]] = None,
    ) -> list[ContainerItem]: ...

    async def create_container(
        self,
        neighborhood_id: UUID,
        code: str,
        lat: float,
        lng: float,
        capacity_liters: int,
    ) -> ContainerItem: ...


class PostgresContainerRepository:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def list_containers(
        self,
        neighborhood_id: Optional[UUID] = None,
        bbox: Optional[tuple[float, float, float, float]] = None,
    ) -> list[ContainerItem]:
        conditions: list[str] = []
        params: list[object] = []

        if neighborhood_id is not None:
            params.append(neighborhood_id)
            conditions.append(f"c.neighborhood_id = ${len(params)}")

        if bbox is not None:
            min_lat, min_lng, max_lat, max_lng = bbox
            base_idx = len(params)
            params.extend([min_lng, min_lat, max_lng, max_lat])
            envelope = (
                f"ST_MakeEnvelope(${base_idx + 1}, ${base_idx + 2}, "
                f"${base_idx + 3}, ${base_idx + 4}, 4326)"
            )
            conditions.append(
                f"(c.location && {envelope}::geography AND ST_Intersects(c.location::geometry, {envelope}))"
            )

        where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        query = f"""
            SELECT
                c.id,
                c.neighborhood_id,
                c.code,
                ST_Y(c.location::geometry) AS lat,
                ST_X(c.location::geometry) AS lng,
                c.capacity_liters,
                last_log.fill_level AS last_fill_level,
                last_log.status_label AS last_status_label,
                last_log.measured_at AS last_measured_at
            FROM public.containers c
            LEFT JOIN LATERAL (
                SELECT fl.fill_level, fl.status_label, fl.measured_at
                FROM public.fill_logs fl
                WHERE fl.container_id = c.id
                ORDER BY fl.measured_at DESC
                LIMIT 1
            ) last_log ON TRUE
            {where_sql}
            ORDER BY c.code ASC
        """

        async with self._pool.acquire() as conn:
            rows = await conn.fetch(query, *params)

        return [
            ContainerItem(
                id=row["id"],
                neighborhood_id=row["neighborhood_id"],
                code=row["code"],
                lat=float(row["lat"]),
                lng=float(row["lng"]),
                capacity_liters=int(row["capacity_liters"]),
                last_fill_level=row["last_fill_level"],
                last_status_label=row["last_status_label"],
                last_measured_at=row["last_measured_at"],
            )
            for row in rows
        ]

    async def create_container(
        self,
        neighborhood_id: UUID,
        code: str,
        lat: float,
        lng: float,
        capacity_liters: int,
    ) -> ContainerItem:
        query = """
            INSERT INTO public.containers (neighborhood_id, code, location, capacity_liters)
            VALUES ($1, $2, ST_SetSRID(ST_MakePoint($3, $4), 4326)::geography, $5)
            RETURNING
                id,
                neighborhood_id,
                code,
                ST_Y(location::geometry) AS lat,
                ST_X(location::geometry) AS lng,
                capacity_liters
        """
        try:
            async with self._pool.acquire() as conn:
                row = await conn.fetchrow(
                    query,
                    neighborhood_id,
                    code,
                    lng,  # X = longitude
                    lat,  # Y = latitude
                    capacity_liters,
                )
        except asyncpg.UniqueViolationError as exc:
            raise ContainerConflictError("Bu konteyner kodu zaten kayıtlı.") from exc
        except asyncpg.ForeignKeyViolationError as exc:
            raise ContainerNotFoundError("Belirtilen mahalle (neighborhood_id) bulunamadı.") from exc

        return ContainerItem(
            id=row["id"],
            neighborhood_id=row["neighborhood_id"],
            code=row["code"],
            lat=float(row["lat"]),
            lng=float(row["lng"]),
            capacity_liters=int(row["capacity_liters"]),
            last_fill_level=None,
            last_status_label=None,
            last_measured_at=None,
        )
