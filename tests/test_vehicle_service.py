from datetime import date

import pytest

from app.core.errors import NotFoundError
from app.domain.vehicle import VehicleRecord
from app.repositories.governance_repo import GovernanceRepository
from app.services.vehicle_service import Outcome, VehicleService, WriteContext

PRIORITY = {"MANUAL": 100, "CDH": 50, "IG_DOM": 40, "VDWH": 10}
VIN = "WBA5R1C00LFH12345"


def record(**overrides) -> VehicleRecord:
    data = {
        "vin": VIN,
        "brand": "BMW",
        "model_code": "G20",
        "fuel_type": "PETROL",
        "drive_type": "RWD",
        "displacement_cc": 1998,
        "production_plant": "ROS",
        "production_date": date(2024, 3, 15),
        "market": "ZA",
        "color_code": "300",
    }
    return VehicleRecord(**(data | overrides))


@pytest.fixture
def service(session):
    return VehicleService(session, PRIORITY)


async def upsert(service, rec, source="IG_DOM", actor="system:test"):
    ctx = WriteContext(source_system=source, actor=actor, notes=["n1"])
    result = await service.upsert(rec, ctx)
    await service.session.commit()  # the caller owns the transaction
    return result


async def test_new_vin_creates_version_1_with_audit_and_lineage(service, session):
    result = await upsert(service, record())

    assert result.outcome == Outcome.CREATED and result.version == 1
    versions = await service.history(VIN)
    assert [(v.version, v.valid_to) for v in versions] == [(1, None)]

    gov = GovernanceRepository(session)
    assert [a.action for a in await gov.audit_for("vehicle", VIN)] == ["CREATE"]
    lineage = await gov.lineage_for(VIN)
    assert [(e.operation, e.notes) for e in lineage] == [("CREATED", ["n1"])]


async def test_same_record_twice_is_a_no_op(service):
    await upsert(service, record())
    result = await upsert(service, record())

    assert result.outcome == Outcome.UNCHANGED
    assert len(await service.history(VIN)) == 1  # no new version written


async def test_change_closes_old_version_and_audits_only_the_diff(service, session):
    await upsert(service, record())
    result = await upsert(service, record(color_code="475"), source="CDH")

    assert result.outcome == Outcome.UPDATED
    assert result.changed_fields == ["color_code"]
    v1, v2 = await service.history(VIN)
    assert v1.valid_to is not None and v2.valid_to is None
    assert v2.data["color_code"] == "475"

    update = (await GovernanceRepository(session).audit_for("vehicle", VIN))[-1]
    assert (update.before, update.after) == ({"color_code": "300"}, {"color_code": "475"})
    assert (await service.get(VIN)).source_system == "CDH"


async def test_less_trusted_source_cannot_overwrite(service):
    await upsert(service, record(), source="CDH")
    result = await upsert(service, record(color_code="999"), source="VDWH")

    assert result.outcome == Outcome.SKIPPED_PRECEDENCE
    assert (await service.get(VIN)).color_code == "300"


async def test_merged_vehicle_is_frozen(service, session):
    await upsert(service, record())
    vehicle = await service.get(VIN)
    vehicle.is_active, vehicle.merged_into_vin = False, "WMW21DH0XN2R98765"
    await session.commit()

    result = await upsert(service, record(color_code="475"), source="MANUAL")
    assert result.outcome == Outcome.SKIPPED_MERGED


async def test_unknown_vin_raises_not_found(service):
    with pytest.raises(NotFoundError):
        await service.get("WBA0000000000000X")
