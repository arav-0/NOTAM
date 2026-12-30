"""Engine A: ICAO NOTAM Parser, Q-code Decoder, Geometry Builder & Event Extractor."""

from __future__ import annotations

import math
import re
from datetime import datetime, timezone
from typing import Any

from shapely.geometry import Polygon

from app.data.aviation_nav import resolve_nav_point
from app.data.q_codes import decode_q_code
from app.engines.llm_explainer import generate_explanation

_HEADER_RE = re.compile(
    r"^\s*\(?\s*([A-Z]\d{3,4}/\d{2}|[A-Z]{2,5}\d{3,5}(?:/\d{2})?)\s+NOTAM([NRC])(?:\s+([A-Z]\d{3,4}/\d{2}))?",
    re.IGNORECASE | re.MULTILINE,
)

_Q_LINE_RE = re.compile(
    r"Q\)\s*([A-Z]{4})\s*/\s*(Q[A-Z]{4})\s*/\s*([A-Z]{1,3})\s*/\s*([A-Z]{1,4})\s*/\s*([A-Z]{1,3})\s*/\s*(\d{3})\s*/\s*(\d{3})\s*/\s*(\d{4}[NS])(\d{5}[EW])(\d{3})?",
    re.IGNORECASE,
)

_FIELD_SPLIT_RE = re.compile(r"(?:^|\s)([A-G])\)\s*", re.MULTILINE)
_YYMMDDHHMM_RE = re.compile(r"(\d{10})")


def parse_icao_coords(lat_token: str, lon_token: str) -> tuple[float, float] | None:
    """Convert ICAO Q-line coordinates (e.g., 2834N, 07706E) to decimal degrees."""
    try:
        lat_deg = int(lat_token[0:2])
        lat_min = int(lat_token[2:4])
        lat_hem = lat_token[4].upper()
        lat = lat_deg + lat_min / 60.0
        if lat_hem == "S":
            lat = -lat

        lon_deg = int(lon_token[0:3])
        lon_min = int(lon_token[3:5])
        lon_hem = lon_token[5].upper()
        lon = lon_deg + lon_min / 60.0
        if lon_hem == "W":
            lon = -lon

        if -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0:
            return round(lat, 5), round(lon, 5)
    except Exception:
        return None
    return None


def parse_yymmddhhmm(token: str | None) -> datetime | None:
    """Parse ICAO 10-digit UTC timestamp YYMMDDHHMM into timezone-aware UTC datetime."""
    if not token:
        return None
    m = _YYMMDDHHMM_RE.search(token)
    if not m:
        return None
    raw = m.group(1)
    yy = int(raw[0:2])
    year = 2000 + yy if yy < 80 else 1900 + yy
    month = int(raw[2:4])
    day = int(raw[4:6])
    hour = int(raw[6:8])
    minute = int(raw[8:10])
    try:
        # Handle 24:00 ICAO convention gracefully if present
        if hour == 24 and minute == 0:
            dt = datetime(year, month, day, 23, 59, tzinfo=timezone.utc)
        else:
            dt = datetime(year, month, day, hour, minute, tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def parse_altitude_token(token: str | None) -> tuple[int | None, str]:
    """Parse altitude string (SFC, GND, UNL, FL120, 5000FT AMSL, 1500FT AGL) -> (feet, ref)."""
    if not token:
        return None, "UNKNOWN"
    t = token.strip().upper()
    if t in {"SFC", "GND", "SURFACE", "GROUND"}:
        return 0, "SFC"
    if t in {"UNL", "UNLIMITED"}:
        return 99900, "UNL"

    fl_match = re.search(r"FL\s*(\d{2,3})", t)
    if fl_match:
        return int(fl_match.group(1)) * 100, "FL"

    ft_match = re.search(r"(\d{1,6})\s*(?:FT|FEET)?", t)
    if ft_match:
        val = int(ft_match.group(1))
        if "AGL" in t:
            return val, "AGL"
        if "AMSL" in t or "MSL" in t:
            return val, "AMSL"
        return val, "AMSL"

    m_match = re.search(r"(\d{1,5})\s*M\b", t)
    if m_match:
        val = int(round(int(m_match.group(1)) * 3.28084))
        return val, "AGL" if "AGL" in t else "AMSL"

    return None, "UNKNOWN"


def build_circle_polygon_wkt(
    center_lat: float, center_lon: float, radius_nm: float, num_points: int = 36
) -> str:
    """Construct a geodesic-approximated WGS84 circle polygon in WKT."""
    r_nm = max(float(radius_nm), 0.5)
    lat_deg_per_nm = 1.0 / 60.0
    cos_lat = max(math.cos(math.radians(center_lat)), 0.1)
    lon_deg_per_nm = 1.0 / (60.0 * cos_lat)

    coords: list[tuple[float, float]] = []
    for i in range(num_points):
        angle = 2.0 * math.pi * i / num_points
        d_lat = r_nm * math.sin(angle) * lat_deg_per_nm
        d_lon = r_nm * math.cos(angle) * lon_deg_per_nm
        coords.append((round(center_lon + d_lon, 6), round(center_lat + d_lat, 6)))
    coords.append(coords[0])
    poly = Polygon(coords)
    return poly.wkt


def extract_facility_and_state(
    text: str, q_decoded: dict[str, str], location_code: str
) -> tuple[str, str, str]:
    """Extract canonical affected facility, operational state, and restriction category."""
    upper = (text or "").upper()
    category = q_decoded.get("category", "OTHER")
    op_state = q_decoded.get("operational_state", "UNKNOWN")

    # Identify specific facility
    facility = "GENERAL"
    rwy_match = re.search(r"\b(?:RWY|RUNWAY)\s*(\d{2}[LRC]?(?:\s*/\s*\d{2}[LRC]?)?)", upper)
    twy_match = re.search(r"\b(?:TWY|TAXIWAY)\s*([A-Z0-9]{1,4}(?:\s*/\s*[A-Z0-9]{1,4})?)", upper)
    ils_match = re.search(
        r"\b(ILS|INSTRUMENT LANDING SYSTEM|GP|LOC)\s*(?:RWY\s*)?(\d{2}[LRC]?)?", upper
    )
    vor_match = re.search(
        r"\b(VOR|VHF OMNIDIRECTIONAL RANGE|DME|DVOR|NDB)\s*([A-Z]{2,4})?", upper
    )
    airspace_match = re.search(r"\b(TRA|TSA|DANGER AREA|RESTRICTED AREA|PROHIBITED AREA|TMA|CTR|AIRSPACE)\s*([A-Z0-9\-]+)?", upper)

    if rwy_match:
        rwy_id = re.sub(r"\s+", "", rwy_match.group(1)).replace("/", "_")
        facility = f"RUNWAY_{rwy_id}"
        if category == "OTHER":
            category = "RUNWAY_RESTRICTION"
    elif twy_match:
        twy_id = re.sub(r"\s+", "", twy_match.group(1)).replace("/", "_")
        facility = f"TAXIWAY_{twy_id}"
        if category == "OTHER":
            category = "TAXIWAY_CLOSURE"
    elif ils_match:
        kind = "ILS" if ils_match.group(1) == "INSTRUMENT LANDING SYSTEM" else ils_match.group(1)
        rwy_part = f"_{ils_match.group(2)}" if ils_match.group(2) else ""
        facility = f"{kind}{rwy_part}"
        if category == "OTHER":
            category = "NAVIGATION_AID_UNSERVICEABLE"
    elif vor_match:
        kind = "VOR" if vor_match.group(1) == "VHF OMNIDIRECTIONAL RANGE" else vor_match.group(1)
        ident = f"_{vor_match.group(2)}" if vor_match.group(2) else ""
        facility = f"{kind}{ident}"
        if category == "OTHER":
            category = "NAVIGATION_AID_UNSERVICEABLE"
    elif airspace_match:
        ident = f"_{airspace_match.group(2)}" if airspace_match.group(2) else ""
        facility = f"AIRSPACE{ident}".replace("-", "_")
        if category == "OTHER":
            category = "AIRSPACE_RESTRICTION"
    elif "AERODROME" in upper or re.search(r"\bAD\s+CLSD\b", upper) or "AIRPORT CLOSED" in upper:
        facility = f"AERODROME_{location_code}"
        category = "AIRPORT_CLOSURE"
    elif any(k in upper for k in ("OBST", "CRANE", "MAST", "TOWER")):
        facility = "OBSTACLE"
        if category == "OTHER":
            category = "TEMPORARY_OBSTACLE"
    elif any(k in upper for k in ("PAPI", "ALS", "REDL", "RCL", "LIGHT", "LGT")):
        facility = "LIGHTING"
        if category == "OTHER":
            category = "LIGHTING_UNSERVICEABLE"
    elif any(k in upper for k in ("FREQ", "VHF", "TWR", "APP", "ATC", "RADAR", "CPDLC", "COM")):
        facility = "COMMUNICATION"
        if category == "OTHER":
            category = "COMMUNICATION_OUTAGE"

    # Refine operational state and closure vs restriction from E-field wording
    if re.search(r"\b(DEACT|DEACTIVATED|CANCELLED|CNL)\b", upper):
        op_state = "DEACTIVATED"
    elif re.search(r"\b(CLSD|CLOSED)\b", upper):
        op_state = "CLOSED"
        if facility.startswith("RUNWAY_") and not re.search(r"\b(PART|PORTION|RESTR|WIP ONLY)\b", upper):
            category = "RUNWAY_CLOSURE"
        elif facility.startswith("TAXIWAY_"):
            category = "TAXIWAY_CLOSURE"
        elif facility.startswith("AERODROME_"):
            category = "AIRPORT_CLOSURE"
    elif re.search(r"\b(OPN|OPEN|AVBL|AVAILABLE|OPERATIONAL|NORMAL OPS|RESUMED)\b", upper) and not re.search(
        r"\b(NOT AVBL|UNAVBL|NO LONGER)\b", upper
    ):
        op_state = "OPEN"
    elif re.search(r"\b(U/S|UNSERVICEABLE|UNSVC|OUT OF SERVICE|UNAVBL|NOT AVBL|WITHDRAWN|FAIL)\b", upper):
        op_state = "UNSERVICEABLE"
    elif re.search(r"\b(WIP|WORK IN PROGRESS|MAINT|MAINTENANCE|RESURFACING)\b", upper):
        op_state = "WIP"
        if facility.startswith("RUNWAY_") and category == "OTHER":
            category = "RUNWAY_RESTRICTION"
    elif re.search(r"\b(ACT|ACTIVE|ACTIVATED|EXER|FIRING)\b", upper):
        op_state = "ACTIVE"
        if category == "OTHER":
            category = "AIRSPACE_RESTRICTION"
    elif re.search(r"\b(LIMITED|RESTRICTED|DISPLACED|TORA|LDA|CAUTION)\b", upper):
        op_state = "RESTRICTED"

    return facility, op_state, category


def split_raw_notams(raw_batch: str) -> list[str]:
    """Split a text file/paste containing multiple ICAO NOTAMs into individual notices."""
    text = raw_batch.strip()
    if not text:
        return []

    # First check if there are multiple NOTAM header lines (e.g. A1234/26 NOTAMN)
    matches = list(_HEADER_RE.finditer(text))
    if len(matches) > 1:
        chunks: list[str] = []
        for idx, m in enumerate(matches):
            start = m.start()
            end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)
        return chunks

    # Fallback: split on double newlines
    blocks = [b.strip() for b in re.split(r"\n\s*\n+", text) if b.strip()]
    return blocks if blocks else [text]


def parse_notam_text(raw_text: str, source: str = "MANUAL_UPLOAD") -> dict[str, Any]:
    """Parse raw ICAO or semi-structured NOTAM text into validated structured fields."""
    cleaned = re.sub(r"\r\n?", "\n", raw_text).strip()
    # Preserve raw_text verbatim, normalize spaces for parsing
    normalized = re.sub(r"[ \t]+", " ", cleaned)
    warnings: list[str] = []

    notam_number = "UNKNOWN"
    series: str | None = None
    notam_type = "N"
    referenced_notam_number: str | None = None

    h_match = _HEADER_RE.search(normalized)
    if h_match:
        notam_number = h_match.group(1).upper()
        series = notam_number[0] if notam_number[0].isalpha() else None
        notam_type = h_match.group(2).upper()
        if h_match.group(3):
            referenced_notam_number = h_match.group(3).upper()
    else:
        num_match = re.search(r"\b([A-Z]\d{3,4}/\d{2})\b", normalized)
        if num_match:
            notam_number = num_match.group(1).upper()
            series = notam_number[0]
        else:
            warnings.append("Missing standard NOTAM header/identifier.")

    # Parse Q-line
    fir_code: str | None = None
    q_code: str | None = None
    traffic: str | None = None
    purpose: str | None = None
    scope: str | None = None
    q_lower_ft: int | None = None
    q_upper_ft: int | None = None
    center_lat: float | None = None
    center_lon: float | None = None
    radius_nm: float | None = None
    geometry_source = "NONE"

    q_match = _Q_LINE_RE.search(normalized)
    if q_match:
        fir_code = q_match.group(1).upper()
        q_code = q_match.group(2).upper()
        traffic = q_match.group(3).upper()
        purpose = q_match.group(4).upper()
        scope = q_match.group(5).upper()
        q_lower_ft = int(q_match.group(6)) * 100
        q_upper_ft = int(q_match.group(7)) * 100
        coords = parse_icao_coords(q_match.group(8), q_match.group(9))
        if coords:
            center_lat, center_lon = coords
            geometry_source = "Q_LINE"
        if q_match.group(10):
            radius_nm = float(int(q_match.group(10)))
            if radius_nm == 0:
                radius_nm = 5.0
    else:
        warnings.append("No standard Q-line found; using field/E-text heuristics.")

    # Extract A-G fields
    fields: dict[str, str] = {}
    splits = list(_FIELD_SPLIT_RE.finditer(normalized))
    for i, m in enumerate(splits):
        key = m.group(1).upper()
        val_start = m.end()
        val_end = splits[i + 1].start() if i + 1 < len(splits) else len(normalized)
        val = normalized[val_start:val_end].strip()
        # Strip trailing ')' if wrapped in outer parens
        if val.endswith(")") and "(" not in val:
            val = val[:-1].strip()
        fields[key] = val

    location_code = "ZZZZ"
    if "A" in fields and fields["A"]:
        loc_m = re.search(r"\b([A-Z]{4})\b", fields["A"].upper())
        if loc_m:
            location_code = loc_m.group(1)
    elif fir_code:
        location_code = fir_code
    else:
        loc_m = re.search(r"\b(V[A-Z]{3}|EG[A-Z]{2}|OM[A-Z]{2}|WS[A-Z]{2}|OT[A-Z]{2})\b", normalized.upper())
        if loc_m:
            location_code = loc_m.group(1)
        else:
            warnings.append("Missing A) location code.")

    effective_start = parse_yymmddhhmm(fields.get("B"))
    c_raw = fields.get("C", "")
    is_permanent = "PERM" in c_raw.upper()
    effective_end = None if is_permanent else parse_yymmddhhmm(c_raw)
    schedule = fields.get("D")
    description = fields.get("E") or normalized

    # Altitude: prefer explicit F)/G) fields when present, else Q-line limits
    lower_alt_ft: int | None = None
    upper_alt_ft: int | None = None
    vertical_reference = "UNKNOWN"

    if "F" in fields or "G" in fields:
        f_val, f_ref = parse_altitude_token(fields.get("F"))
        g_val, g_ref = parse_altitude_token(fields.get("G"))
        lower_alt_ft = f_val
        upper_alt_ft = g_val
        vertical_reference = g_ref if g_ref not in {"UNKNOWN", "UNL"} else f_ref
        if vertical_reference == "UNKNOWN" and (f_ref != "UNKNOWN" or g_ref != "UNKNOWN"):
            vertical_reference = f_ref if f_ref != "UNKNOWN" else g_ref
    elif q_lower_ft is not None and q_upper_ft is not None:
        # Preserve Q-line FL bounds only when meaningful (not purely aerodrome 000/999 placeholder unless airspace)
        if not (q_lower_ft == 0 and q_upper_ft == 99900 and scope == "A"):
            lower_alt_ft = q_lower_ft
            upper_alt_ft = q_upper_ft
            vertical_reference = "FL"

    # Decode Q-code and extract structured event
    q_decoded = decode_q_code(q_code)
    facility, op_state, restriction_type = extract_facility_and_state(
        description, q_decoded, location_code
    )

    # Geometry fallback using airport/FIR coordinates if Q-line coords missing
    if center_lat is None or center_lon is None:
        nav = resolve_nav_point(location_code)
        if nav:
            center_lat = nav.lat
            center_lon = nav.lon
            radius_nm = radius_nm or (50.0 if nav.kind == "FIR" else 5.0)
            geometry_source = "NAV_LOOKUP_FALLBACK"

    geometry_wkt: str | None = None
    if center_lat is not None and center_lon is not None:
        effective_radius = radius_nm if radius_nm is not None else 5.0
        radius_nm = effective_radius
        geometry_wkt = build_circle_polygon_wkt(center_lat, center_lon, effective_radius)

    parsed_dict: dict[str, Any] = {
        "notam_number": notam_number,
        "series": series,
        "notam_type": notam_type,
        "referenced_notam_number": referenced_notam_number,
        "location_code": location_code,
        "fir_code": fir_code,
        "q_code": q_code,
        "q_code_meaning": q_decoded.get("meaning"),
        "traffic": traffic,
        "purpose": purpose,
        "scope": scope,
        "raw_text": cleaned,
        "description": description,
        "restriction_type": restriction_type,
        "affected_facility": facility,
        "operational_state": op_state,
        "effective_start": effective_start,
        "effective_end": effective_end,
        "is_permanent": is_permanent,
        "schedule": schedule,
        "lower_altitude_ft": lower_alt_ft,
        "upper_altitude_ft": upper_alt_ft,
        "vertical_reference": vertical_reference,
        "center_lat": center_lat,
        "center_lon": center_lon,
        "radius_nm": radius_nm,
        "geometry_wkt": geometry_wkt,
        "geometry_source": geometry_source,
        "source": source,
        "validation_warnings": warnings,
    }
    parsed_dict["decoded_text"] = generate_explanation(parsed_dict)
    return parsed_dict
