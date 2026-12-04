import re
from app.domain.issues import Issue

VIN_REGEX= re.compile(r"^[A-HJ-NPR-Z0-9]{17}$")

_TRANSLIT={

    **{c:i for i,c in enumerate("ABCDEFGH",start=1)},
    **{c: i for i, c in enumerate("JKLMN", start=1)},
    "P": 7,
    "R": 9,
    **{c: i for i, c in enumerate("STUVWXYZ", start=2)},
}

_WEIGHTS = (8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2)


# World Manufacturer Identifier (first 3 chars) -> brand
WMI_BRANDS = {"WBA": "BMW", "WBS": "BMW", "WBY": "BMW", "WMW": "MINI", "SCA": "ROLLS_ROYCE"}

# I, O, Q are illegal in a VIN, so these substitutions are the standard correction
_ILLEGAL_FIX = str.maketrans({"I": "1", "O": "0", "Q": "0"})


def normalize_vin(raw:str)-> tuple[str , list[str]]:
    notes:list[str]=[]

    vin = re.sub(r"[\s\-_.]", "", raw).upper()
    if vin!=raw:
        notes.append("vin: removed separators / upper-cased")
    fixed=vin.translate(_ILLEGAL_FIX)
    if fixed!=vin:
        notes.append("vin: replaced illegal chars I,O,Q with 1,0,0")
    return fixed, notes


def compute_check_digit(vin:str)->str:

    total=sum(
        (int(c) if c.isdigit() else _TRANSLIT.get(c, 0)) * w for c, w in zip(vin, _WEIGHTS, strict=True)
    )

    remainder=total%11
    return "X" if remainder==10 else str(remainder)

def validate_vin(vin:str,*,enforce_check_digit:bool=True)->list[Issue]:
    if not VIN_REGEX.fullmatch(vin):
        return [Issue("vin", "vin_format", "VIN must be 17 chars, A-Z/0-9, without I, O, Q")]
    issues: list[Issue] = []
    if enforce_check_digit and vin[8] != (expected := compute_check_digit(vin)):
        issues.append(
            Issue("vin", "vin_check_digit", f"check digit is {vin[8]}, expected {expected}")
        )
    if vin[:3] not in WMI_BRANDS:
        issues.append(Issue("vin", "vin_unknown_wmi", f"unknown manufacturer code {vin[:3]}"))
    return issues

def brand_for_vin(vin:str)->str:
    return WMI_BRANDS.get(vin[:3], "UNKNOWN")



