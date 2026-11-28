from fastapi import APIRouter, Depends, HTTPException, status

from app.core.security import AuthenticatedUser, get_current_user
from app.routing.schemas import OptimizeRouteRequest, OptimizeRouteResponse
from app.routing.service import (
    RouteNeighborhoodNotFoundError,
    RoutingService,
    get_routing_service,
)

router = APIRouter(prefix="/api/v1/routes", tags=["routes"])


@router.post("/optimize", response_model=OptimizeRouteResponse)
async def optimize_route(
    payload: OptimizeRouteRequest,
    _user: AuthenticatedUser = Depends(get_current_user),
    service: RoutingService = Depends(get_routing_service),
) -> OptimizeRouteResponse:
    try:
        return await service.optimize_route(payload)
    except RouteNeighborhoodNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
