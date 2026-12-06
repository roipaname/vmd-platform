"""The ONLY way a vehicle gets written. Decides create / update / skip, and records
version, audit and lineage for every decision. Never commits: the caller owns the
transaction, so one API call or one ingestion chunk is all-or-nothing."""

import json
import uuid
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.db.base import utcnow
from app.domain.vehicle import VehicleRecord
from app.models import Vehicle, VehicleVersion
from app.repositories.governance_repo import GovernanceRepository
from app.repositories.vehicle_repo import VehicleRepository

BUSINESS_FIELDS = tuple(VehicleRecord.model_fields)  # vin, brand, model_code, ...


class Outcome(StrEnum):
    CREATED = "CREATED"
    UPDATED = "UPDATED"
    UNCHANGED = "UNCHANGED"
    SKIPPED_PRECEDENCE = "SKIPPED_PRECEDENCE"  # a more trusted source owns this record
    SKIPPED_MERGED = "SKIPPED_MERGED"  # record was merged into another VIN


@dataclass(frozen=True)
class WriteContext:
    """Who/where/why for one write. Travels with the record into audit and lineage."""

    source_system: str  # IG_DOM, CDH, VDWH, MANUAL
    actor: str  # "system:ingestion" or a person
    job_id: uuid.UUID | None = None
    source_record_id: str | None = None
    notes: list[str] = field(default_factory=list)  # from normalize_record()
    reason: str | None = None


@dataclass(frozen=True)
class UpsertResult:
    outcome: Outcome
    vin: str
    version: int
    changed_fields: list[str] = field(default_factory=list)


def _jsonable(data: dict[str, Any]) -> dict[str, Any]:
    """dates/enums -> plain JSON types, for JSONB columns."""
    return json.loads(json.dumps(data, default=str))


class VehicleService:
    def __init__(self, session: AsyncSession, source_priority: dict[str, int]) -> None:
        self.session = session
        self.vehicles = VehicleRepository(session)
        self.governance = GovernanceRepository(session)
        self.source_priority = source_priority

    # ---- reads -----------------------------------------------------------------
    async def get(self, vin: str) -> Vehicle:
        vehicle = await self.vehicles.get_by_vin(vin)
        if vehicle is None:
            raise NotFoundError(f"Vehicle {vin} not found", details={"vin": vin})
        return vehicle

    async def history(self, vin: str) -> list[VehicleVersion]:
        vehicle = await self.get(vin)
        return await self.vehicles.get_versions(vehicle.id)

    # ---- the write path --------------------------------------------------------
    async def upsert(self, rec: VehicleRecord, ctx: WriteContext) -> UpsertResult:
        new_hash = rec.content_hash()
        existing = await self.vehicles.get_by_vin(rec.vin, for_update=True)

        # 1. Brand-new VIN -> version 1
        if existing is None:
            return await self._create(rec, new_hash, ctx)

        # 2. Merged duplicates are frozen; data must go to the survivor instead
        if not existing.is_active:
            return self._skip(rec, existing, Outcome.SKIPPED_MERGED, ctx)

        # 3. Same content -> nothing to do (this is what makes re-runs safe)
        if existing.record_hash == new_hash:
            return self._skip(rec, existing, Outcome.UNCHANGED, ctx)

        # 4. Survivorship: a less trusted source may not overwrite a more trusted one
        if self._priority(ctx.source_system) < self._priority(existing.source_system):
            return self._skip(rec, existing, Outcome.SKIPPED_PRECEDENCE, ctx)

        # 5. Real change -> close old version, write new one
        return await self._update(existing, rec, new_hash, ctx)

    # ---- internals -------------------------------------------------------------
    def _priority(self, source_system: str) -> int:
        return self.source_priority.get(source_system, 0)

    def _lineage(self, vin: str, outcome: Outcome, ctx: WriteContext) -> None:
        self.governance.lineage(
            vin=vin,
            source_system=ctx.source_system,
            operation=outcome,
            job_id=ctx.job_id,
            source_record_id=ctx.source_record_id,
            notes=ctx.notes,
        )

    def _skip(
        self, rec: VehicleRecord, existing: Vehicle, outcome: Outcome, ctx: WriteContext
    ) -> UpsertResult:
        self._lineage(rec.vin, outcome, ctx)  # we still record that the source sent it
        return UpsertResult(outcome, rec.vin, existing.current_version)

    async def _create(self, rec: VehicleRecord, new_hash: str, ctx: WriteContext) -> UpsertResult:
        vehicle = Vehicle(
            **rec.model_dump(),
            record_hash=new_hash,
            source_system=ctx.source_system,
            current_version=1,
        )
        self.vehicles.add(vehicle)
        await self.vehicles.flush()  # sends the INSERT so vehicle.id exists for the version row

        snapshot = rec.model_dump(mode="json")
        self.vehicles.add_version(
            VehicleVersion(
                vehicle_id=vehicle.id,
                version=1,
                data=snapshot,
                record_hash=new_hash,
                changed_by=ctx.actor,
                change_reason=ctx.reason,
            )
        )
        self.governance.audit(
            entity_type="vehicle", entity_id=rec.vin, action="CREATE", actor=ctx.actor,
            after=snapshot,
        )  # fmt: skip
        self._lineage(rec.vin, Outcome.CREATED, ctx)
        return UpsertResult(Outcome.CREATED, rec.vin, 1, list(BUSINESS_FIELDS))

    async def _update(
        self, vehicle: Vehicle, rec: VehicleRecord, new_hash: str, ctx: WriteContext
    ) -> UpsertResult:
        old = {f: getattr(vehicle, f) for f in BUSINESS_FIELDS}
        new = rec.model_dump()
        changed = [f for f in BUSINESS_FIELDS if old[f] != new[f]]

        now = utcnow()
        await self.vehicles.close_current_version(vehicle.id, now)
        for f in changed:
            setattr(vehicle, f, new[f])
        vehicle.record_hash = new_hash
        vehicle.source_system = ctx.source_system
        vehicle.current_version += 1

        self.vehicles.add_version(
            VehicleVersion(
                vehicle_id=vehicle.id,
                version=vehicle.current_version,
                data=rec.model_dump(mode="json"),
                record_hash=new_hash,
                valid_from=now,
                changed_by=ctx.actor,
                change_reason=ctx.reason,
            )
        )
        self.governance.audit(
            entity_type="vehicle", entity_id=rec.vin, action="UPDATE", actor=ctx.actor,
            before=_jsonable({f: old[f] for f in changed}),
            after=_jsonable({f: new[f] for f in changed}),
        )  # fmt: skip
        self._lineage(rec.vin, Outcome.UPDATED, ctx)
        return UpsertResult(Outcome.UPDATED, rec.vin, vehicle.current_version, changed)
