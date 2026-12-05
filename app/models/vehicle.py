"""The golden record (vehicles) and its full history (vehicle_versions)."""

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, Timestamps, UUIDPk, utcnow


class Vehicle(UUIDPk, Timestamps, Base):
    """Current state of one vehicle. Exactly one row per VIN."""

    __tablename__ = "vehicles"

    vin: Mapped[str] = mapped_column(String(17), unique=True)
    brand: Mapped[str] = mapped_column(String(20))
    model_code: Mapped[str] = mapped_column(String(10))
    model_name: Mapped[str | None] = mapped_column(String(80))
    body_type: Mapped[str | None] = mapped_column(String(30))
    engine_code: Mapped[str | None] = mapped_column(String(20))
    fuel_type: Mapped[str] = mapped_column(String(10))  # str, not a PG ENUM: see guide
    drive_type: Mapped[str] = mapped_column(String(5))
    displacement_cc: Mapped[int | None]
    production_plant: Mapped[str] = mapped_column(String(5))
    production_date: Mapped[date]
    market: Mapped[str] = mapped_column(String(2))
    color_code: Mapped[str | None] = mapped_column(String(10))

    # Governance columns
    record_hash: Mapped[str] = mapped_column(String(64))
    current_version: Mapped[int] = mapped_column(default=1)
    source_system: Mapped[str] = mapped_column(String(20))
    is_active: Mapped[bool] = mapped_column(default=True)
    merged_into_vin: Mapped[str | None] = mapped_column(String(17))

    versions: Mapped[list["VehicleVersion"]] = relationship(
        back_populates="vehicle", order_by="VehicleVersion.version", lazy="raise"
    )

    __table_args__ = (
        # Filters in the API + "blocking" key for duplicate detection
        Index("ix_vehicles_plant_date_model", "production_plant", "production_date", "model_code"),
    )


class VehicleVersion(UUIDPk, Base):
    """Append-only history (SCD Type 2). valid_to IS NULL means current version."""

    __tablename__ = "vehicle_versions"

    vehicle_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"))
    version: Mapped[int]
    data: Mapped[dict[str, Any]]  # full VehicleRecord snapshot
    record_hash: Mapped[str] = mapped_column(String(64))
    valid_from: Mapped[datetime] = mapped_column(default=utcnow)
    valid_to: Mapped[datetime | None]
    changed_by: Mapped[str] = mapped_column(String(100))
    change_reason: Mapped[str | None] = mapped_column(String(200))

    vehicle: Mapped[Vehicle] = relationship(back_populates="versions")

    __table_args__ = (UniqueConstraint("vehicle_id", "version"),)
