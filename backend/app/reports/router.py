from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.security import AuthenticatedUser, get_current_user
from app.reports.schemas import NeighborhoodReportResponse, PeriodMonths
from app.reports.service import (
    NeighborhoodNotFoundError,
    ReportService,
    get_report_service,
)

router = APIRouter(prefix="/api/v1/reports", tags=["reports"])


@router.get(
    "/neighborhood/{neighborhood_id}",
    response_model=NeighborhoodReportResponse,
)
async def get_neighborhood_report(
    neighborhood_id: UUID,
    months: int = Query(default=6),
    day_of_week: Optional[int] = Query(default=None, ge=0, le=6),
    _user: AuthenticatedUser = Depends(get_current_user),
    service: ReportService = Depends(get_report_service),
) -> NeighborhoodReportResponse:
    if months not in (1, 3, 6):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="months parametresi yalnızca 1, 3 veya 6 olabilir.",
        )
    try:
        return await service.get_neighborhood_report(
            neighborhood_id=neighborhood_id,
            months=months,  # type: ignore[arg-type]
            day_of_week=day_of_week,
        )
    except NeighborhoodNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
