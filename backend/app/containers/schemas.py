from datetime import datetime
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, Field, field_validator

from app.core.constants import StatusLabel


class ContainerItem(BaseModel):
    id: UUID
    neighborhood_id: UUID
    code: str
    lat: float
    lng: float
    capacity_liters: int
    last_fill_level: Optional[int] = None
    last_status_label: Optional[StatusLabel] = None
    last_measured_at: Optional[datetime] = None


class ContainerListResponse(BaseModel):
    containers: list[ContainerItem]


class CreateContainerRequest(BaseModel):
    neighborhood_id: UUID
    code: str = Field(..., min_length=1, max_length=64)
    lat: float = Field(..., ge=-90.0, le=90.0)
    lng: float = Field(..., ge=-180.0, le=180.0)
    capacity_liters: int = Field(default=800, gt=0)

    @field_validator("code")
    @classmethod
    def strip_and_validate_code(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Konteyner kodu boş olamaz.")
        return cleaned
