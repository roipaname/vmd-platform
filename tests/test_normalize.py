from datetime import date

import pytest

from app.domain.normalize import normalize_record


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Benzin", "PETROL"),
        ("gasoline", "PETROL"),
        ("Elektro", "BEV"),
        ("diesel", "DIESEL"),
    ],
)
def test_fuel_synonyms(raw, expected):
    rec, _ = normalize_record({"fuel_type": raw})
    assert rec["fuel_type"] == expected


@pytest.mark.parametrize("raw", ["2024-03-15", "15.03.2024", "20240315", "15/03/2024"])
def test_date_formats(raw):
    rec, _ = normalize_record({"production_date": raw})
    assert rec["production_date"] == date(2024, 3, 15)


def test_unknown_values_are_left_for_validation_to_reject():
    rec, _ = normalize_record({"fuel_type": "Hydrogen", "production_date": "next tuesday"})
    assert rec == {"fuel_type": "Hydrogen", "production_date": "next tuesday"}


def test_blank_strings_become_none_and_codes_upper():
    rec, _ = normalize_record({"color_code": "  ", "market": "za", "model_code": " g20 "})
    assert rec == {"color_code": None, "market": "ZA", "model_code": "G20"}


def test_normalize_is_idempotent():
    raw = {"vin": "wba5r1c00lfh12345", "fuel_type": "Allrad", "production_date": "15.03.2024"}
    once, _ = normalize_record(raw)
    twice, notes = normalize_record(once)
    assert once == twice
    assert notes == []
