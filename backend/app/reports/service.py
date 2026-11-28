from typing import Optional
from uuid import UUID
import asyncpg
from fastapi import Depends

from app.core.constants import DAY_NAMES_TR
from app.core.database import get_optional_db_pool
from app.core.demo_store import demo_store
from app.reports.repository import PostgresReportRepository, ReportRepositoryProtocol
from app.reports.schemas import DailyTrendPoint, NeighborhoodReportResponse, PeriodMonths


class NeighborhoodNotFoundError(Exception):
    """Raised when requested neighborhood_id does not exist."""


class ReportService:
    def __init__(self, repo: ReportRepositoryProtocol) -> None:
        self._repo = repo

    async def get_neighborhood_report(
        self,
        neighborhood_id: UUID,
        months: PeriodMonths = 6,
        day_of_week: Optional[int] = None,
    ) -> NeighborhoodReportResponse:
        if not await self._repo.neighborhood_exists(neighborhood_id):
            raise NeighborhoodNotFoundError("Belirtilen mahalle (neighborhood_id) bulunamadı.")

        raw_trends = await self._repo.fetch_daily_trends(
            neighborhood_id=neighborhood_id,
            months=months,
            day_of_week=day_of_week,
        )
        trend_map = {dow: (avg_lvl, rc_cnt) for dow, avg_lvl, rc_cnt in raw_trends}

        target_days = [day_of_week] if day_of_week is not None else list(range(7))
        daily_trends = [
            DailyTrendPoint(
                day_of_week=dow,
                day_name=DAY_NAMES_TR[dow],
                avg_fill_level=trend_map.get(dow, (0.0, 0))[0],
                risky_critical_count=trend_map.get(dow, (0.0, 0))[1],
            )
            for dow in target_days
        ]

        top_critical = await self._repo.fetch_top_critical_containers(
            neighborhood_id=neighborhood_id,
            months=months,
            day_of_week=day_of_week,
            limit=10,
        )

        return NeighborhoodReportResponse(
            neighborhood_id=neighborhood_id,
            period_months=months,
            daily_trends=daily_trends,
            top_critical_containers=top_critical,
        )


def get_report_service(
    pool: Optional[asyncpg.Pool] = Depends(get_optional_db_pool),
) -> ReportService:
    if pool is None:
        return ReportService(demo_store)
    return ReportService(PostgresReportRepository(pool))
