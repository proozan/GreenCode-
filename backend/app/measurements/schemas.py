from datetime import datetime
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, Field, model_validator

from app.core.constants import FILL_LEVEL_TO_LABEL, StatusLabel, validate_level_and_label


class CreateMeasurementRequest(BaseModel):
    container_id: UUID
    fill_level: int = Field(..., ge=1, le=5)
    status_label: Optional[StatusLabel] = None
    note: Optional[str] = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def ensure_matching_status_label(self) -> "CreateMeasurementRequest":
        if self.status_label is None:
            self.status_label = FILL_LEVEL_TO_LABEL[self.fill_level]
        elif not validate_level_and_label(self.fill_level, self.status_label):
            expected = FILL_LEVEL_TO_LABEL[self.fill_level]
            raise ValueError(
                f"fill_level={self.fill_level} için status_label '{expected}' olmalıdır, '{self.status_label}' gönderildi."
            )
        return self


class MeasurementResponse(BaseModel):
    id: UUID
    container_id: UUID
    fill_level: int
    status_label: StatusLabel
    day_of_week: int
    measured_at: datetime
