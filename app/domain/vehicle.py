"""The canonical vehicle record: the one shape every source is converted into."""

import hashlib
import json
from datetime import date
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class FuelType(StrEnum):
    PETROL = "PETROL"
    DIESEL = "DIESEL"
    BEV = "BEV"
    PHEV = "PHEV"
    MHEV = "MHEV"


class DriveType(StrEnum):
    RWD = "RWD"
    FWD = "FWD"
    AWD = "AWD"


class Plant(StrEnum):
    MUC = "MUC"  # Munich
    DGF = "DGF"  # Dingolfing
    RGB = "RGB"  # Regensburg
    LEI = "LEI"  # Leipzig
    DEB = "DEB"  # Debrecen
    SPA = "SPA"  # Spartanburg
    ROS = "ROS"  # Rosslyn, South Africa
    SHY = "SHY"  # Shenyang
    OXF = "OXF"  # Oxford (MINI)


class VehicleRecord(BaseModel):
    """Strict: wrong types or unknown enum values raise, extra keys are rejected."""

    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)

    vin: str = Field(min_length=17, max_length=17)
    brand: str
    model_code: str = Field(min_length=2, max_length=10)
    model_name: str | None = None
    body_type: str | None = None
    engine_code: str | None = None
    fuel_type: FuelType
    drive_type: DriveType
    displacement_cc: int | None = Field(default=None, ge=0, le=8000)
    production_plant: Plant
    production_date: date
    market: str = Field(pattern=r"^[A-Z]{2}$")  # ISO 3166-1 alpha-2
    color_code: str | None = None

    def content_hash(self) -> str:
        """Stable fingerprint of the business content. Same data -> same hash."""
        canonical = json.dumps(self.model_dump(mode="json"), sort_keys=True)
        return hashlib.sha256(canonical.encode()).hexdigest()
