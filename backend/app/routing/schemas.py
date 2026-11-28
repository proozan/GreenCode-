from typing import Literal, Optional
from uuid import UUID
from pydantic import BaseModel, Field

RoutingMode = Literal["realtime", "historical_prediction"]


class StartLocation(BaseModel):
    lat: float = Field(..., ge=-90.0, le=90.0)
    lng: float = Field(..., ge=-180.0, le=180.0)


class OptimizeRouteRequest(BaseModel):
    neighborhood_id: UUID
    min_fill_level: int = Field(default=4, ge=1, le=5)
    mode: RoutingMode = "realtime"
    day_of_week: Optional[int] = Field(default=None, ge=0, le=6)
    start_location: StartLocation


class OrderedStop(BaseModel):
    order: int
    container_id: UUID
    code: str
    lat: float
    lng: float
    fill_level: int


class LineStringGeometry(BaseModel):
    type: Literal["LineString"] = "LineString"
    coordinates: list[list[float]]


class OptimizeRouteResponse(BaseModel):
    route_id: Optional[UUID] = None
    total_distance_meters: int
    estimated_duration_seconds: int
    ordered_stops: list[OrderedStop]
    route_geometry: LineStringGeometry
    message: str


class CandidateContainer(BaseModel):
    container_id: UUID
    code: str
    lat: float
    lng: float
    fill_level: int


class CachedRoutePlan(BaseModel):
    id: UUID
    neighborhood_id: UUID
    min_fill_level: int
    mode: RoutingMode
    day_of_week: Optional[int] = None
    ordered_container_ids: list[UUID]
    total_distance_meters: int
    estimated_duration_seconds: int
    route_geometry: LineStringGeometry
