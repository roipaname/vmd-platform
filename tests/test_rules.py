from datetime import date, timedelta

from app.domain.rules import validate_record


def good(**overrides):
    rec = {
        "vin": "WBA5R1C00LFH12345",
        "brand": "BMW",
        "model_code": "G20",
        "fuel_type": "PETROL",
        "drive_type": "RWD",
        "displacement_cc": 1998,
        "production_plant": "ROS",
        "production_date": date(2024, 3, 15),
        "market": "ZA",
    }
    return rec | overrides


def codes(issues):
    return sorted(i.code for i in issues)


def test_good_record_passes():
    rec, issues = validate_record(good())
    assert issues == []
    assert rec is not None and rec.production_plant == "ROS"


def test_brand_must_match_vin_prefix():
    _, issues = validate_record(good(brand="MINI"))
    assert codes(issues) == ["brand_wmi_mismatch"]


def test_bev_cannot_have_displacement():
    _, issues = validate_record(good(fuel_type="BEV"))
    assert codes(issues) == ["bev_has_displacement"]


def test_future_production_date_rejected():
    _, issues = validate_record(good(production_date=date.today() + timedelta(days=1)))
    assert codes(issues) == ["production_date_range"]


def test_schema_errors_are_all_reported_at_once():
    _, issues = validate_record(good(fuel_type="HYDROGEN", production_plant="XXX", extra="x"))
    assert {i.field for i in issues} == {"fuel_type", "production_plant", "extra"}


def test_hash_is_stable_and_content_sensitive():
    a, _ = validate_record(good())
    b, _ = validate_record(good())
    c, _ = validate_record(good(color_code="475"))
    assert a.content_hash() == b.content_hash() != c.content_hash()
