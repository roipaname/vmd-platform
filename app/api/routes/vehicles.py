from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Principal, get_session, get_settings, get_vehicle_service, require_role
from app.core.config import Settings
from app.core.errors import (
    PreconditionFailedError,
    PreconditionRequiredError,
    ValidationFailedError,
)
from app.domain.normalize import normalize_record
from app.domain.rules import validate_record
from app.repositories.governance_repo import GovernanceRepository
from app.schemas.vehicle import (
    AuditOut,
    LineageOut,
    VehicleIn,
    VehicleOut,
    VehiclePage,
    VersionOut,
)
from app.services.vehicle_service import Outcome, VehicleService, WriteContext

router = APIRouter(prefix="/vehicles", tags=["vehicles"])

Reader = Annotated[Principal, Depends(require_role("reader"))]
Steward = Annotated[Principal, Depends(require_role("steward"))]
Service = Annotated[VehicleService, Depends(get_vehicle_service)]


def _etag(version: int) -> str:
    return f'"{version}"'


def _parse_if_match(value: str) -> str:
    return value.removeprefix("W/").strip('"')


@router.get("", response_model=VehiclePage)
async def list_vehicles(
    _: Reader,
    service: Service,
    after: str | None = Query(default=None, description="Cursor: last VIN of previous page"),
    limit: int = Query(default=50, ge=1, le=500),
    plant: str | None = None,
    model_code: str | None = None,
    market: str | None = None,
) -> VehiclePage:
    rows = await service.vehicles.list_page(
        limit=limit + 1, after_vin=after, plant=plant, model_code=model_code, market=market
    )
    has_more = len(rows) > limit
    rows = rows[:limit]
    return VehiclePage(
        items=[VehicleOut.model_validate(v) for v in rows],
        next_cursor=rows[-1].vin if has_more else None,
    )


@router.get("/{vin}", response_model=VehicleOut)
async def get_vehicle(vin: str, _: Reader, service: Service, response: Response) -> VehicleOut:
    vehicle = await service.get(vin)
    response.headers["ETag"] = _etag(vehicle.current_version)
    return VehicleOut.model_validate(vehicle)


@router.put("/{vin}", response_model=VehicleOut)
async def put_vehicle(
    vin: str,
    body: VehicleIn,
    principal: Steward,
    service: Service,
    response: Response,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    if_match: str | None = Header(default=None),
) -> VehicleOut:
    """Create or correct a vehicle by hand (source MANUAL, highest priority).
    Updating requires If-Match with the ETag from GET, so nobody overwrites a
    change they haven't seen (optimistic concurrency)."""
    raw = body.model_dump(exclude={"change_reason"}) | {"vin": vin}
    data, notes = normalize_record(raw)
    record, issues = validate_record(data, enforce_check_digit=settings.enforce_vin_check_digit)
    if record is None:
        raise ValidationFailedError(
            "Vehicle failed validation", details={"issues": [asdict(i) for i in issues]}
        )

    existing = await service.vehicles.get_by_vin(record.vin, for_update=True)
    if existing is not None:
        if if_match is None:
            raise PreconditionRequiredError(
                "Updating requires an If-Match header with the current ETag",
                details={"current_etag": _etag(existing.current_version)},
            )
        if _parse_if_match(if_match) != str(existing.current_version):
            raise PreconditionFailedError(
                "Vehicle was changed by someone else; GET it again and retry",
                details={"current_etag": _etag(existing.current_version)},
            )

    ctx = WriteContext(
        source_system="MANUAL", actor=principal.name, notes=notes, reason=body.change_reason
    )
    result = await service.upsert(record, ctx)
    await session.commit()  # the route owns the transaction

    vehicle = await service.get(record.vin)
    response.status_code = 201 if result.outcome == Outcome.CREATED else 200
    response.headers["ETag"] = _etag(vehicle.current_version)
    response.headers["X-Upsert-Outcome"] = result.outcome
    return VehicleOut.model_validate(vehicle)


@router.get("/{vin}/history", response_model=list[VersionOut])
async def vehicle_history(vin: str, _: Reader, service: Service) -> list[VersionOut]:
    return [VersionOut.model_validate(v) for v in await service.history(vin)]


@router.get("/{vin}/audit", response_model=list[AuditOut])
async def vehicle_audit(vin: str, _: Reader, service: Service) -> list[AuditOut]:
    await service.get(vin)  # 404 if unknown
    rows = await GovernanceRepository(service.session).audit_for("vehicle", vin)
    return [AuditOut.model_validate(r) for r in rows]


@router.get("/{vin}/lineage", response_model=list[LineageOut])
async def vehicle_lineage(vin: str, _: Reader, service: Service) -> list[LineageOut]:
    await service.get(vin)
    rows = await GovernanceRepository(service.session).lineage_for(vin)
    return [LineageOut.model_validate(r) for r in rows]
