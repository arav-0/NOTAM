"""ICAO Doc 8400 aviation abbreviation expansion table."""

from __future__ import annotations

import re

ABBREVIATIONS: dict[str, str] = {
    "RWY": "runway",
    "TWY": "taxiway",
    "AD": "aerodrome",
    "CLSD": "closed",
    "OPN": "open",
    "WIP": "work in progress",
    "MAINT": "maintenance",
    "U/S": "unserviceable",
    "UNSVC": "unserviceable",
    "AVBL": "available",
    "UNAVBL": "unavailable",
    "NOT AVBL": "not available",
    "UFN": "until further notice",
    "PERM": "permanent",
    "EST": "estimated",
    "TEMPO": "temporary",
    "ACT": "active",
    "DEACT": "deactivated",
    "ILS": "Instrument Landing System",
    "GP": "glide path",
    "LOC": "localizer",
    "VOR": "VHF omnidirectional range",
    "DME": "distance measuring equipment",
    "NDB": "non-directional beacon",
    "PAPI": "precision approach path indicator",
    "ALS": "approach lighting system",
    "RCL": "runway centre line",
    "REDL": "runway edge lights",
    "TMA": "terminal control area",
    "CTR": "control zone",
    "FIR": "flight information region",
    "ATZ": "aerodrome traffic zone",
    "TRA": "temporary reserved area",
    "TSA": "temporary segregated area",
    "ACFT": "aircraft",
    "LDG": "landing",
    "TKOF": "takeoff",
    "DEP": "departure",
    "ARR": "arrival",
    "ALT": "altitude",
    "FL": "flight level",
    "SFC": "surface",
    "GND": "ground",
    "UNL": "unlimited",
    "AMSL": "above mean sea level",
    "AGL": "above ground level",
    "HJ": "sunrise to sunset",
    "HN": "sunset to sunrise",
    "H24": "24 hours",
    "PPR": "prior permission required",
    "CTC": "contact",
    "ATC": "air traffic control",
    "TWR": "aerodrome control tower",
    "APP": "approach control",
    "ACC": "area control centre",
    "FREQ": "frequency",
    "OBST": "obstacle",
    "LGT": "lighted",
    "LGTD": "lighted",
    "UNLGTD": "unlighted",
    "TORA": "takeoff run available",
    "TODA": "takeoff distance available",
    "ASDA": "accelerate-stop distance available",
    "LDA": "landing distance available",
    "MIL": "military",
    "EXER": "exercise",
    "UAS": "unmanned aircraft system",
    "UAV": "unmanned aerial vehicle",
    "NM": "nautical miles",
    "FT": "feet",
    "BTN": "between",
    "EXC": "except",
    "DUE": "due",
    "OPS": "operations",
    "INTL": "international",
    "THR": "threshold",
    "DISP": "displaced",
}

_SORTED_TOKENS = sorted(ABBREVIATIONS.keys(), key=len, reverse=True)
_ABBR_PATTERN = re.compile(
    r"(?<![A-Z0-9/])(" + "|".join(re.escape(k) for k in _SORTED_TOKENS) + r")(?![A-Z0-9/])",
    re.IGNORECASE,
)


def expand_abbreviations(text: str) -> str:
    """Expand known ICAO abbreviations while preserving readability."""
    if not text:
        return ""

    def _replace(match: re.Match[str]) -> str:
        token = match.group(1).upper()
        return ABBREVIATIONS.get(token, match.group(1))

    expanded = _ABBR_PATTERN.sub(_replace, text)
    return re.sub(r"\s+", " ", expanded).strip()
