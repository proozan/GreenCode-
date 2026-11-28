from typing import Literal
from uuid import UUID
from pydantic import BaseModel

PeriodMonths = Literal[1, 3, 6]


class DailyTrendPoint(BaseModel):
    day_of_week: int
    day_name: str
    avg_fill_level: float
    risky_critical_count: int


class CriticalContainerStat(BaseModel):
    container_id: UUID
    code: str
    avg_fill_level: float
    risky_critical_count: int


class NeighborhoodReportResponse(BaseModel):
    neighborhood_id: UUID
    period_months: int
    daily_trends: list[DailyTrendPoint]
    top_critical_containers: list[CriticalContainerStat]
