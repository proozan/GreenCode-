import json
from typing import Optional, Protocol
from uuid import UUID
import asyncpg

from app.routing.schemas import CachedRoutePlan, CandidateContainer, LineStringGeometry


class RoutingRepositoryProtocol(Protocol):
    async def neighborhood_exists(self, neighborhood_id: UUID) -> bool: ...

    async def get_cached_route_plan(
        self,
        neighborhood_id: UUID,
        min_fill_level: int,
        mode: str,
        day_of_week: Optional[int],
    ) -> Optional[CachedRoutePlan]: ...

    async def clear_route_plans_for_neighborhood(self, neighborhood_id: UUID) -> None: ...

    async def save_route_plan(
        self,
        neighborhood_id: UUID,
        min_fill_level: int,
        mode: str,
        day_of_week: Optional[int],
        ordered_container_ids: list[UUID],
        total_distance_meters: int,
        estimated_duration_seconds: int,
        route_geometry: LineStringGeometry,
    ) -> UUID: ...

    async def get_realtime_candidates(
        self, neighborhood_id: UUID, min_fill_level: int
    ) -> list[CandidateContainer]: ...

    async def get_historical_candidates(
        self, neighborhood_id: UUID, min_fill_level: int, day_of_week: int
    ) -> list[CandidateContainer]: ...

    async def get_containers_by_ids(
        self, container_ids: list[UUID]
    ) -> dict[UUID, CandidateContainer]: ...


class PostgresRoutingRepository:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def neighborhood_exists(self, neighborhood_id: UUID) -> bool:
        query = "SELECT EXISTS (SELECT 1 FROM public.neighborhoods WHERE id = $1)"
        async with self._pool.acquire() as conn:
            exists = await conn.fetchval(query, neighborhood_id)
        return bool(exists)

    async def get_cached_route_plan(
        self,
        neighborhood_id: UUID,
        min_fill_level: int,
        mode: str,
        day_of_week: Optional[int],
    ) -> Optional[CachedRoutePlan]:
        query = """
            SELECT
                id,
                neighborhood_id,
                min_fill_level,
                mode,
                day_of_week,
                ordered_container_ids,
                total_distance_meters,
                estimated_duration_seconds,
                route_geometry
            FROM public.route_plans
            WHERE neighborhood_id = $1
              AND min_fill_level = $2
              AND mode = $3
              AND day_of_week IS NOT DISTINCT FROM $4
            ORDER BY created_at DESC
            LIMIT 1
        """
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(query, neighborhood_id, min_fill_level, mode, day_of_week)

        if row is None:
            return None

        raw_ids = row["ordered_container_ids"]
        parsed_ids = json.loads(raw_ids) if isinstance(raw_ids, str) else raw_ids
        raw_geom = row["route_geometry"]
        parsed_geom = json.loads(raw_geom) if isinstance(raw_geom, str) else raw_geom

        return CachedRoutePlan(
            id=row["id"],
            neighborhood_id=row["neighborhood_id"],
            min_fill_level=int(row["min_fill_level"]),
            mode=row["mode"],
            day_of_week=row["day_of_week"],
            ordered_container_ids=[UUID(str(cid)) for cid in parsed_ids],
            total_distance_meters=int(row["total_distance_meters"]),
            estimated_duration_seconds=int(row["estimated_duration_seconds"]),
            route_geometry=LineStringGeometry(**parsed_geom),
        )

    async def clear_route_plans_for_neighborhood(self, neighborhood_id: UUID) -> None:
        query = "DELETE FROM public.route_plans WHERE neighborhood_id = $1"
        async with self._pool.acquire() as conn:
            await conn.execute(query, neighborhood_id)

    async def save_route_plan(
        self,
        neighborhood_id: UUID,
        min_fill_level: int,
        mode: str,
        day_of_week: Optional[int],
        ordered_container_ids: list[UUID],
        total_distance_meters: int,
        estimated_duration_seconds: int,
        route_geometry: LineStringGeometry,
    ) -> UUID:
        query = """
            INSERT INTO public.route_plans (
                neighborhood_id,
                min_fill_level,
                mode,
                day_of_week,
                ordered_container_ids,
                total_distance_meters,
                estimated_duration_seconds,
                route_geometry
            )
            VALUES ($1, $2, $3, $4, $5::jsonb, $6, $7, $8::jsonb)
            RETURNING id
        """
        ids_json = json.dumps([str(cid) for cid in ordered_container_ids])
        geom_json = json.dumps(route_geometry.model_dump())

        async with self._pool.acquire() as conn:
            plan_id = await conn.fetchval(
                query,
                neighborhood_id,
                min_fill_level,
                mode,
                day_of_week,
                ids_json,
                total_distance_meters,
                estimated_duration_seconds,
                geom_json,
            )
        return plan_id

    async def get_realtime_candidates(
        self, neighborhood_id: UUID, min_fill_level: int
    ) -> list[CandidateContainer]:
        query = """
            SELECT
                c.id AS container_id,
                c.code,
                ST_Y(c.location::geometry) AS lat,
                ST_X(c.location::geometry) AS lng,
                last_log.fill_level
            FROM public.containers c
            INNER JOIN LATERAL (
                SELECT fl.fill_level
                FROM public.fill_logs fl
                WHERE fl.container_id = c.id
                ORDER BY fl.measured_at DESC
                LIMIT 1
            ) last_log ON TRUE
            WHERE c.neighborhood_id = $1
              AND last_log.fill_level >= $2
            ORDER BY c.code ASC
        """
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(query, neighborhood_id, min_fill_level)

        return [
            CandidateContainer(
                container_id=row["container_id"],
                code=row["code"],
                lat=float(row["lat"]),
                lng=float(row["lng"]),
                fill_level=int(row["fill_level"]),
            )
            for row in rows
        ]

    async def get_historical_candidates(
        self, neighborhood_id: UUID, min_fill_level: int, day_of_week: int
    ) -> list[CandidateContainer]:
        # plan.md Bölüm 4.2: Son 6 ay seçili günde AVG(fill_level) >= min_fill_level olan konteynerler
        query = """
            SELECT
                c.id AS container_id,
                c.code,
                ST_Y(c.location::geometry) AS lat,
                ST_X(c.location::geometry) AS lng,
                AVG(fl.fill_level) AS avg_fill_level
            FROM public.fill_logs fl
            INNER JOIN public.containers c ON c.id = fl.container_id
            WHERE c.neighborhood_id = $1
              AND fl.measured_at >= NOW() - INTERVAL '6 months'
              AND fl.day_of_week = $2
            GROUP BY c.id, c.code, c.location
            HAVING AVG(fl.fill_level) >= $3
            ORDER BY AVG(fl.fill_level) DESC, c.code ASC
        """
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(query, neighborhood_id, day_of_week, float(min_fill_level))

        return [
            CandidateContainer(
                container_id=row["container_id"],
                code=row["code"],
                lat=float(row["lat"]),
                lng=float(row["lng"]),
                fill_level=max(min_fill_level, min(5, int(round(float(row["avg_fill_level"]))))),
            )
            for row in rows
        ]

    async def get_containers_by_ids(
        self, container_ids: list[UUID]
    ) -> dict[UUID, CandidateContainer]:
        if not container_ids:
            return {}
        query = """
            SELECT
                c.id AS container_id,
                c.code,
                ST_Y(c.location::geometry) AS lat,
                ST_X(c.location::geometry) AS lng,
                COALESCE(last_log.fill_level, 4) AS fill_level
            FROM public.containers c
            LEFT JOIN LATERAL (
                SELECT fl.fill_level
                FROM public.fill_logs fl
                WHERE fl.container_id = c.id
                ORDER BY fl.measured_at DESC
                LIMIT 1
            ) last_log ON TRUE
            WHERE c.id = ANY($1::uuid[])
        """
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(query, container_ids)

        return {
            row["container_id"]: CandidateContainer(
                container_id=row["container_id"],
                code=row["code"],
                lat=float(row["lat"]),
                lng=float(row["lng"]),
                fill_level=int(row["fill_level"]),
            )
            for row in rows
        }
