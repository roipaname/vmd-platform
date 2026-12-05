from datetime import date

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import selectinload

from app.db.base import Base
from app.models import Vehicle, VehicleVersion


@pytest.fixture
async def session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with async_sessionmaker(engine, expire_on_commit=False)() as s:
        yield s
    await engine.dispose()


def make_vehicle(vin="WBA5R1C00LFH12345"):
    return Vehicle(
        vin=vin,
        brand="BMW",
        model_code="G20",
        fuel_type="PETROL",
        drive_type="RWD",
        displacement_cc=1998,
        production_plant="ROS",
        production_date=date(2024, 3, 15),
        market="ZA",
        record_hash="a" * 64,
        source_system="IG_DOM",
    )


async def test_vehicle_with_first_version(session):
    v = make_vehicle()
    session.add(v)
    await session.flush()  # assigns v.id without committing
    session.add(
        VehicleVersion(
            vehicle_id=v.id,
            version=1,
            data={"vin": v.vin},
            record_hash=v.record_hash,
            changed_by="test",
        )
    )
    await session.commit()

    loaded = await session.scalar(
        select(Vehicle).options(selectinload(Vehicle.versions)).where(Vehicle.vin == v.vin)
    )
    assert loaded.current_version == 1 and loaded.is_active
    assert [ver.version for ver in loaded.versions] == [1]


async def test_vin_is_unique(session):
    session.add_all([make_vehicle(), make_vehicle()])
    with pytest.raises(IntegrityError):
        await session.commit()
