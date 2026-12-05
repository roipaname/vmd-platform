"""Turn messy source values into canonical ones. Never guesses: unknown stays as-is
so validation rejects it and the record goes to quarantine with a clear reason."""

from datetime import date, datetime
from typing import Any

from app.domain.vin import normalize_vin

FUEL_SYNONYMS = {
    "PETROL": "PETROL", "BENZIN": "PETROL", "GASOLINE": "PETROL", "OTTO": "PETROL",
    "DIESEL": "DIESEL",
    "BEV": "BEV", "EV": "BEV", "ELEKTRO": "BEV", "ELECTRIC": "BEV",
    "PHEV": "PHEV", "PLUG-IN HYBRID": "PHEV",
    "MHEV": "MHEV", "MILD HYBRID": "MHEV",
}  # fmt: skip
DRIVE_SYNONYMS = {
    "RWD": "RWD", "HECK": "RWD", "HECKANTRIEB": "RWD", "SDRIVE": "RWD",
    "FWD": "FWD", "FRONT": "FWD", "FRONTANTRIEB": "FWD",
    "AWD": "AWD", "ALLRAD": "AWD", "XDRIVE": "AWD", "ALL4": "AWD", "4WD": "AWD",
}  # fmt: skip
DATE_FORMATS = ("%Y-%m-%d", "%d.%m.%Y", "%Y%m%d", "%d/%m/%Y")

UPPER_FIELDS = ("brand", "model_code", "engine_code", "production_plant", "market", "color_code")


def parse_date(value: Any) -> date | Any:
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        for fmt in DATE_FORMATS:
            try:
                return datetime.strptime(value.strip(), fmt).date()
            except ValueError:
                continue
    return value  # leave it; validation will reject it with a clear message


def _clean_str(value: Any) -> Any:
    if isinstance(value, str):
        value = value.strip()
        return value or None  # "" and "   " become None
    return value


def normalize_record(raw: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Return (normalized_dict, notes). Does not validate."""
    rec = {k: _clean_str(v) for k, v in raw.items()}
    notes: list[str] = []

    if isinstance(rec.get("vin"), str):
        rec["vin"], vin_notes = normalize_vin(rec["vin"])
        notes += vin_notes
    for field in UPPER_FIELDS:
        if isinstance(rec.get(field), str):
            rec[field] = rec[field].upper()
    for field, synonyms in (("fuel_type", FUEL_SYNONYMS), ("drive_type", DRIVE_SYNONYMS)):
        value = rec.get(field)
        if isinstance(value, str) and (mapped := synonyms.get(value.upper())):
            if mapped != value:
                notes.append(f"{field}: '{value}' -> '{mapped}'")
            rec[field] = mapped
    if "production_date" in rec:
        rec["production_date"] = parse_date(rec["production_date"])
    if isinstance(rec.get("displacement_cc"), str) and rec["displacement_cc"].isdigit():
        rec["displacement_cc"] = int(rec["displacement_cc"])
    return rec, notes
