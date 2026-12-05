"""Validation = schema checks (Pydantic) + business rules (here).
Returns ALL issues, not just the first, so a steward can fix a record in one go."""

from datetime import date
from typing import Any

from pydantic import ValidationError

from app.domain.issues import Issue
from app.domain.vehicle import FuelType, VehicleRecord
from app.domain.vin import brand_for_vin, validate_vin

EARLIEST_PRODUCTION = date(1990, 1, 1)


def check_business_rules(rec: VehicleRecord, *, enforce_check_digit: bool) -> list[Issue]:
    issues = validate_vin(rec.vin, enforce_check_digit=enforce_check_digit)

    expected_brand = brand_for_vin(rec.vin)
    if expected_brand and rec.brand != expected_brand:
        issues.append(
            Issue(
                "brand",
                "brand_wmi_mismatch",
                f"VIN prefix {rec.vin[:3]} means {expected_brand}, got {rec.brand}",
            )
        )
    if rec.fuel_type == FuelType.BEV and rec.displacement_cc:
        issues.append(
            Issue(
                "displacement_cc",
                "bev_has_displacement",
                "a battery-electric vehicle cannot have engine displacement",
            )
        )
    if rec.fuel_type != FuelType.BEV and not rec.displacement_cc:
        issues.append(
            Issue(
                "displacement_cc",
                "ice_missing_displacement",
                "combustion or hybrid vehicles need displacement_cc",
            )
        )
    if not EARLIEST_PRODUCTION <= rec.production_date <= date.today():
        issues.append(
            Issue(
                "production_date",
                "production_date_range",
                f"{rec.production_date} is outside {EARLIEST_PRODUCTION}..today",
            )
        )
    return issues


def validate_record(
    data: dict[str, Any], *, enforce_check_digit: bool = True
) -> tuple[VehicleRecord | None, list[Issue]]:
    """Return (record, []) if valid, else (None, issues)."""
    try:
        rec = VehicleRecord.model_validate(data)
    except ValidationError as exc:
        return None, [
            Issue(".".join(str(p) for p in err["loc"]) or "record", err["type"], err["msg"])
            for err in exc.errors()
        ]
    issues = check_business_rules(rec, enforce_check_digit=enforce_check_digit)
    return (None, issues) if issues else (rec, [])
