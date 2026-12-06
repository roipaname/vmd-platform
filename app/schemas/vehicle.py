"""API contracts: what clients send (In) and receive (Out). Kept separate from the
domain model and the DB model so each can change without breaking the others."""

import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class VehicleIn(BaseModel):
    """Deliberately loose types: the body goes through the SAME normalize + validate
    pipeline as IG_DOM data, so 'Benzin' or '15.03.2024' are accepted and cleaned."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "brand": "BMW", "model_code": "G20", "fuel_type": "Benzin",
                "drive_type": "RWD", "displacement_cc": 1998, "production_plant": "ROS",
                "production_date": "15.03.2024", "market": "ZA", "color_code": "300",
                "change_reason": "Corrected paint code from plant report",
            }
        },
    )  # fmt: skip

    brand: str
    model_code: str
    model_name: str | None = None
    body_type: str | None = None
    engine_code: str | None = None
    fuel_type: str
    drive_type: str
    displacement_cc: int | None = None
    production_plant: str
    production_date: date | str
    market: str
    color_code: str | None = None
    change_reason: str | None = Field(default=None, max_length=200)


class VehicleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # build directly from a Vehicle row

    vin: str
    brand: str
    model_code: str
    model_name: str | None
    body_type: str | None
    engine_code: str | None
    fuel_type: str
    drive_type: str
    displacement_cc: int | None
    production_plant: str
    production_date: date
    market: str
    color_code: str | None
    current_version: int
    source_system: str
    is_active: bool
    merged_into_vin: str | None
    updated_at: datetime


class VehiclePage(BaseModel):
    items: list[VehicleOut]
    next_cursor: str | None = Field(description="Pass as ?after= to get the next page")


class VersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    version: int
    valid_from: datetime
    valid_to: datetime | None
    changed_by: str
    change_reason: str | None
    data: dict[str, Any]


class AuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    action: str
    actor: str
    correlation_id: str | None
    before: dict[str, Any] | None
    after: dict[str, Any] | None
    at: datetime


class LineageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    source_system: str
    operation: str
    job_id: uuid.UUID | None
    source_record_id: str | None
    notes: list[Any]
    at: datetime
