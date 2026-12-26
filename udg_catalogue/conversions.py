"""Recompute supported unit conversions independently of the extraction model."""

import math
import re

from udg_catalogue.evidence import fold

NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
SCALE = {
    "distance_mpc": {"Mpc": 1.0, "kpc": 0.001, "pc": 0.000001},
    "effective_radius_kpc": {"kpc": 1.0, "pc": 0.001, "Mpc": 1000.0},
    "stellar_mass_solar": {"M_sun": 1.0, "Msun": 1.0, "M⊙": 1.0},
    "dark_matter_fraction": {"1": 1.0, "fraction": 1.0, "%": 0.01},
    "ra": {"deg": 1.0, "°": 1.0},
    "dec": {"deg": 1.0, "°": 1.0},
}


def converted(field, raw, unit):
    value = fold(raw).strip()
    unit = unit.strip()
    if (field, unit) in {("ra", "h:m:s"), ("dec", "d:m:s")}:
        parts = re.fullmatch(r"([+-]?\d{1,2})[ :]+(\d{1,2})[ :]+(\d{1,2}(?:\.\d+)?)", value)
        if not parts:
            return None
        base, minutes, seconds = map(float, parts.groups())
        if minutes >= 60 or seconds >= 60:
            return None
        degrees = math.copysign(abs(base) + minutes / 60 + seconds / 3600, base)
        if field == "ra":
            return degrees * 15 if 0 <= degrees < 24 else None
        return degrees if abs(degrees) <= 90 else None
    if not re.fullmatch(NUMBER, value):
        return None
    number = float(value)
    if field == "stellar_mass_solar":
        if unit in ("log10(M_sun)", "log10(M*/Msun)", "log10(M⋆/M⊙)", "log10(M/M⊙)"):
            return 10**number if -300 <= number <= 300 else None
        scaled = re.fullmatch(r"10\^(\d{1,2})\s*(?:M⊙|M_sun|Msun)", unit)
        if scaled:
            return number * 10 ** int(scaled[1])
    factor = SCALE.get(field, {}).get(unit)
    return number * factor if factor else None


def conversion_issue(item):
    ev = item["evidence"]
    expected = converted(item["field"], ev.get("original", ""), ev.get("unit", ""))
    if expected is None or not math.isfinite(expected):
        return "unverified-conversion"
    tolerance = 5.01e-7 if ev["unit"] in ("h:m:s", "d:m:s") else 0.0
    if not math.isclose(expected, item["value"], rel_tol=1e-9, abs_tol=tolerance):
        return "conversion-mismatch"
    return None
