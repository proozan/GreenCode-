from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status

from app.core.security import AuthenticatedUser, get_current_user
from app.measurements.schemas import CreateMeasurementRequest, MeasurementResponse
from app.measurements.service import (
    MeasurementService,
    MeasurementTargetNotFoundError,
    get_measurement_service,
)

router = APIRouter(prefix="/api/v1/measurements", tags=["measurements"])


@router.post("", response_model=MeasurementResponse, status_code=status.HTTP_201_CREATED)
async def create_measurement(
    payload: CreateMeasurementRequest,
    background_tasks: BackgroundTasks,
    user: AuthenticatedUser = Depends(get_current_user),
    service: MeasurementService = Depends(get_measurement_service),
) -> MeasurementResponse:
    try:
        measurement, neighborhood_id = await service.record_measurement(
            payload=payload,
            raw_user_id=user.user_id,
        )
    except MeasurementTargetNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    background_tasks.add_task(service.invalidate_neighborhood_route_cache, neighborhood_id)
    return measurement
