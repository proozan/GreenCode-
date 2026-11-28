from typing import Optional, Protocol
from uuid import UUID
import asyncpg

from app.reports.schemas import CriticalContainerStat


class ReportRepositoryProtocol(Protocol):
    async def neighborhood_exists(self, neighborhood_id: UUID) -> bool: ...

    async def fetch_daily_trends(
        self,
        neighborhood_id: UUID,
        months: int,
        day_of_week: Optional[int] = None,
    ) -> list[tuple[int, float, int]]: ...

    async def fetch_top_critical_containers(
        self,
        neighborhood_id: UUID,
        months: int,
        day_of_week: Optional[int] = None,
        limit: int = 10,
    ) -> list[CriticalContainerStat]: ...


class PostgresReportRepository:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def neighborhood_exists(self, neighborhood_id: UUID) -> bool:
        query = "SELECT EXISTS (SELECT 1 FROM public.neighborhoods WHERE id = $1)"
        async with self._pool.acquire() as conn:
            exists = await conn.fetchval(query, neighborhood_id)
        return bool(exists)

    async def fetch_daily_trends(
        self,
        neighborhood_id: UUID,
        months: int,
        day_of_week: Optional[int] = None,
    ) -> list[tuple[int, float, int]]:
        params: list[object] = [neighborhood_id, months]
        dow_clause = ""
        if day_of_week is not None:
            params.append(day_of_week)
            dow_clause = f"AND fl.day_of_week = ${len(params)}"

        query = f"""
            SELECT
                fl.day_of_week,
                ROUND(AVG(fl.fill_level)::numeric, 2) AS avg_fill_level,
                COUNT(*) FILTER (WHERE fl.fill_level >= 4) AS risky_critical_count
            FROM public.fill_logs fl
            INNER JOIN public.containers c ON c.id = fl.container_id
            WHERE c.neighborhood_id = $1
              AND fl.measured_at >= NOW() - make_interval(months => $2)
              {dow_clause}
            GROUP BY fl.day_of_week
            ORDER BY fl.day_of_week ASC
        """

        async with self._pool.acquire() as conn:
            rows = await conn.fetch(query, *params)

        return [
            (
                int(row["day_of_week"]),
                float(row["avg_fill_level"]),
                int(row["risky_critical_count"]),
            )
            for row in rows
        ]

    async def fetch_top_critical_containers(
        self,
        neighborhood_id: UUID,
        months: int,
        day_of_week: Optional[int] = None,
        limit: int = 10,
    ) -> list[CriticalContainerStat]:
        params: list[object] = [neighborhood_id, months]
        dow_clause = ""
        if day_of_week is not None:
            params.append(day_of_week)
            dow_clause = f"AND fl.day_of_week = ${len(params)}"

        params.append(limit)
        limit_placeholder = f"${len(params)}"

        query = f"""
            SELECT
                c.id AS container_id,
                c.code,
                ROUND(AVG(fl.fill_level)::numeric, 2) AS avg_fill_level,
                COUNT(*) FILTER (WHERE fl.fill_level >= 4) AS risky_critical_count
            FROM public.fill_logs fl
            INNER JOIN public.containers c ON c.id = fl.container_id
            WHERE c.neighborhood_id = $1
              AND fl.measured_at >= NOW() - make_interval(months => $2)
              {dow_clause}
            GROUP BY c.id, c.code
            HAVING COUNT(*) FILTER (WHERE fl.fill_level >= 4) > 0
            ORDER BY AVG(fl.fill_level) DESC,
                     COUNT(*) FILTER (WHERE fl.fill_level >= 4) DESC,
                     c.code ASC
            LIMIT {limit_placeholder}
        """

        async with self._pool.acquire() as conn:
            rows = await conn.fetch(query, *params)

        return [
            CriticalContainerStat(
                container_id=row["container_id"],
                code=row["code"],
                avg_fill_level=float(row["avg_fill_level"]),
                risky_critical_count=int(row["risky_critical_count"]),
            )
            for row in rows
        ]
