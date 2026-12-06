"""All SQL for vehicles lives here. Services never build queries themselves."""

import uuid
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Vehicle, VehicleVersion


class VehicleRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_vin(self, vin: str, *, for_update: bool = False) -> Vehicle | None:
        stmt = select(Vehicle).where(Vehicle.vin == vin)
        if for_update:
            # Postgres: lock this row until the transaction ends, so two writers
            # can't both read version 3 and both write version 4. SQLite ignores it.
            stmt = stmt.with_for_update()
        return await self.session.scalar(stmt)

    async def get_versions(self, vehicle_id: uuid.UUID) -> list[VehicleVersion]:
        stmt = (
            select(VehicleVersion)
            .where(VehicleVersion.vehicle_id == vehicle_id)
            .order_by(VehicleVersion.version)
        )
        return list(await self.session.scalars(stmt))

    def add(self, vehicle: Vehicle) -> None:
        self.session.add(vehicle)

    def add_version(self, version: VehicleVersion) -> None:
        self.session.add(version)

    async def close_current_version(self, vehicle_id: uuid.UUID, at: datetime) -> None:
        """SCD2: end the open version (valid_to IS NULL) before adding a new one."""
        await self.session.execute(
            update(VehicleVersion)
            .where(VehicleVersion.vehicle_id == vehicle_id, VehicleVersion.valid_to.is_(None))
            .values(valid_to=at)
        )

    async def flush(self) -> None:
        await self.session.flush()
