import pytest

from app.domain.vin import compute_check_digit, normalize_vin, validate_vin

VALID = ["WBA5R1C00LFH12345", "WMW21DH0XN2R98765", "WBY8P2104N7K45678"]


def test_known_reference_vin_check_digit():
    assert compute_check_digit("1M8GDM9AXKP042788") == "X"  # textbook example


@pytest.mark.parametrize("vin", VALID)
def test_valid_vins_have_no_issues(vin):
    assert validate_vin(vin) == []


def test_wrong_check_digit_is_flagged():
    issues = validate_vin("WBA5R1C01LFH12345")
    assert [i.code for i in issues] == ["vin_check_digit"]


def test_check_digit_can_be_disabled_for_eu_data():
    assert validate_vin("WBA5R1C01LFH12345", enforce_check_digit=False) == []


@pytest.mark.parametrize("bad", ["WBA5R1C00LFH1234", "WBA5R1C00LFH12345X", "WBA5R1C00LFH1234!"])
def test_bad_format(bad):
    assert validate_vin(bad)[0].code == "vin_format"


def test_unknown_manufacturer():
    vin = "1M8GDM9AXKP042788"
    assert [i.code for i in validate_vin(vin)] == ["vin_unknown_wmi"]


def test_normalize_cleans_and_records_notes():
    vin, notes = normalize_vin(" wba5r1c0o-lfh12345 ")
    assert vin == "WBA5R1C00LFH12345"
    assert len(notes) == 2
