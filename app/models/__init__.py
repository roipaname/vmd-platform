"""Import every model here so Base.metadata knows all tables (Alembic needs this)."""

from app.models.governance import AuditLog, LineageEvent
from app.models.ingestion import IngestionJob, QuarantineRecord
from app.models.vehicle import Vehicle, VehicleVersion

__all__ = [
    "AuditLog",
    "IngestionJob",
    "LineageEvent",
    "QuarantineRecord",
    "Vehicle",
    "VehicleVersion",
]
