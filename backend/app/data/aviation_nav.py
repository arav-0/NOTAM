"""Reference coordinates for Indian and international airports, FIRs, waypoints, and custom user fixes."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class NavPoint:
    code: str
    name: str
    lat: float
    lon: float
    elevation_ft: int = 0
    kind: str = "WAYPOINT"  # AIRPORT, FIR, WAYPOINT, NAVAID
    fir: str | None = None


AIRPORTS: dict[str, NavPoint] = {
    "VIDP": NavPoint("VIDP", "Indira Gandhi Intl, Delhi", 28.5562, 77.1000, 777, "AIRPORT", "VIDF"),
    "VABB": NavPoint("VABB", "Chhatrapati Shivaji Maharaj Intl, Mumbai", 19.0896, 72.8656, 39, "AIRPORT", "VABF"),
    "VOBL": NavPoint("VOBL", "Kempegowda Intl, Bengaluru", 13.1986, 77.7066, 3000, "AIRPORT", "VOMF"),
    "VOMM": NavPoint("VOMM", "Chennai Intl", 12.9941, 80.1709, 52, "AIRPORT", "VOMF"),
    "VECC": NavPoint("VECC", "Netaji Subhas Chandra Bose Intl, Kolkata", 22.6547, 88.4467, 16, "AIRPORT", "VECF"),
    "VOHS": NavPoint("VOHS", "Rajiv Gandhi Intl, Hyderabad", 17.2403, 78.4294, 2024, "AIRPORT", "VOMF"),
    "VAAH": NavPoint("VAAH", "Sardar Vallabhbhai Patel Intl, Ahmedabad", 23.0772, 72.6347, 189, "AIRPORT", "VABF"),
    "VAPO": NavPoint("VAPO", "Pune Airport", 18.5822, 73.9197, 1942, "AIRPORT", "VABF"),
    "VOGO": NavPoint("VOGO", "Goa Dabolim Intl", 15.3808, 73.8314, 184, "AIRPORT", "VABF"),
    "VIJP": NavPoint("VIJP", "Jaipur Intl", 26.8242, 75.8122, 1263, "AIRPORT", "VIDF"),
    "VABP": NavPoint("VABP", "Raja Bhoj Airport, Bhopal", 23.2875, 77.3374, 1719, "AIRPORT", "VABF"),
    "VANP": NavPoint("VANP", "Dr. Babasaheb Ambedkar Intl, Nagpur", 21.0922, 79.0472, 1033, "AIRPORT", "VABF"),
    "VOTV": NavPoint("VOTV", "Thiruvananthapuram Intl", 8.4821, 76.9201, 15, "AIRPORT", "VOMF"),
    "VOCI": NavPoint("VOCI", "Cochin Intl", 10.1520, 76.4019, 30, "AIRPORT", "VOMF"),
    "VILK": NavPoint("VILK", "Chaudhary Charan Singh Intl, Lucknow", 26.7606, 80.8893, 410, "AIRPORT", "VIDF"),
    "VIAR": NavPoint("VIAR", "Sri Guru Ram Dass Jee Intl, Amritsar", 31.7096, 74.7973, 756, "AIRPORT", "VIDF"),
    "VIGG": NavPoint("VIGG", "Kangra Gaggal Airport", 32.1651, 76.2634, 2492, "AIRPORT", "VIDF"),
    "VAGN": NavPoint("VAGN", "Jamnagar Airport", 22.4655, 70.0126, 69, "AIRPORT", "VABF"),
    "VAID": NavPoint("VAID", "Devi Ahilyabai Holkar Airport, Indore", 22.7218, 75.8011, 1850, "AIRPORT", "VABF"),
    "VAUU": NavPoint("VAUU", "Aurangabad Airport", 19.8627, 75.3981, 1911, "AIRPORT", "VABF"),
    "VOBZ": NavPoint("VOBZ", "Vijayawada Airport", 16.5304, 80.7968, 82, "AIRPORT", "VOMF"),
    "VOVZ": NavPoint("VOVZ", "Visakhapatnam Airport", 17.7212, 83.2245, 15, "AIRPORT", "VOMF"),
    "VEBS": NavPoint("VEBS", "Biju Patnaik Intl, Bhubaneswar", 20.2444, 85.8178, 138, "AIRPORT", "VECF"),
    "OMDB": NavPoint("OMDB", "Dubai Intl", 25.2532, 55.3657, 62, "AIRPORT", "OMAE"),
    "OTHH": NavPoint("OTHH", "Hamad Intl, Doha", 25.2731, 51.6081, 13, "AIRPORT", "OTDF"),
    "WSSS": NavPoint("WSSS", "Singapore Changi", 1.3644, 103.9915, 22, "AIRPORT", "WSJC"),
    "EGLL": NavPoint("EGLL", "London Heathrow", 51.4700, -0.4543, 83, "AIRPORT", "EGTT"),
}

FIRS: dict[str, NavPoint] = {
    "VIDF": NavPoint("VIDF", "Delhi FIR", 28.55, 77.10, 0, "FIR", "VIDF"),
    "VABF": NavPoint("VABF", "Mumbai FIR", 19.09, 72.87, 0, "FIR", "VABF"),
    "VOMF": NavPoint("VOMF", "Chennai FIR", 13.00, 80.17, 0, "FIR", "VOMF"),
    "VECF": NavPoint("VECF", "Kolkata FIR", 22.65, 88.45, 0, "FIR", "VECF"),
    "OMAE": NavPoint("OMAE", "Emirates FIR", 25.25, 55.36, 0, "FIR", "OMAE"),
    "EGTT": NavPoint("EGTT", "London FIR", 51.47, -0.45, 0, "FIR", "EGTT"),
}

WAYPOINTS: dict[str, NavPoint] = {
    # Delhi (VIDP) <-> Mumbai (VABB)
    "DPN": NavPoint("DPN", "Delhi VOR/DME", 28.5665, 77.1031, 777, "NAVAID", "VIDF"),
    "SAM": NavPoint("SAM", "Sampla Fix", 28.2000, 76.7200, 0, "WAYPOINT", "VIDF"),
    "IKAVA": NavPoint("IKAVA", "IKAVA Enroute Fix", 26.8500, 76.1200, 0, "WAYPOINT", "VIDF"),
    "DOKET": NavPoint("DOKET", "DOKET Enroute Fix", 25.4200, 75.5600, 0, "WAYPOINT", "VIDF"),
    "BPL": NavPoint("BPL", "Bhopal VOR/DME", 23.2875, 77.3374, 1719, "NAVAID", "VABF"),
    "UUD": NavPoint("UUD", "Udaipur VOR/DME", 24.6177, 73.8961, 1684, "NAVAID", "VABF"),
    "BISET": NavPoint("BISET", "BISET Enroute Fix", 22.1800, 74.3200, 0, "WAYPOINT", "VABF"),
    "OPABA": NavPoint("OPABA", "OPABA Enroute Fix", 20.6500, 73.5800, 0, "WAYPOINT", "VABF"),
    "BBB": NavPoint("BBB", "Mumbai VOR/DME", 19.0861, 72.8750, 39, "NAVAID", "VABF"),
    # Bengaluru <-> Delhi / East Coast / International
    "BIA": NavPoint("BIA", "Bengaluru VOR", 13.2000, 77.7000, 3000, "NAVAID", "VOMF"),
    "GULB": NavPoint("GULB", "Gulbarga Enroute Fix", 17.3200, 76.8300, 0, "WAYPOINT", "VOMF"),
    "NNP": NavPoint("NNP", "Nagpur VOR", 21.0922, 79.0472, 1033, "NAVAID", "VABF"),
    "IGRIS": NavPoint("IGRIS", "IGRIS Fix (West)", 23.8000, 70.9000, 0, "WAYPOINT", "VABF"),
    "KAKPO": NavPoint("KAKPO", "KAKPO Fix (Central)", 21.6000, 77.9000, 0, "WAYPOINT", "VABF"),
    "TIGER": NavPoint("TIGER", "TIGER Fix (South)", 16.5000, 75.5000, 0, "WAYPOINT", "VOMF"),
    "BUBNU": NavPoint("BUBNU", "BUBNU Fix (East)", 25.2000, 83.1000, 0, "WAYPOINT", "VECF"),
    "APABO": NavPoint("APABO", "Arabian Sea Transition Fix", 22.4000, 64.5000, 0, "WAYPOINT", "VABF"),
    "PARAR": NavPoint("PARAR", "Gulf Transition Fix", 24.4500, 58.6000, 0, "WAYPOINT", "OMAE"),
    "WAYPOINT_A": NavPoint("WAYPOINT_A", "Demo Corridor Fix A", 25.4200, 75.5600, 0, "WAYPOINT", "VIDF"),
    "WAYPOINT_B": NavPoint("WAYPOINT_B", "Demo Corridor Fix B", 22.1800, 74.3200, 0, "WAYPOINT", "VABF"),
}

_CUSTOM_NAV_FILE = Path(__file__).resolve().parents[2] / "custom_navs.json"
CUSTOM_NAVS: dict[str, NavPoint] = {}


def _load_custom_navs() -> None:
    if not _CUSTOM_NAV_FILE.exists():
        return
    try:
        items = json.loads(_CUSTOM_NAV_FILE.read_text(encoding="utf-8"))
        for row in items:
            np = NavPoint(**row)
            CUSTOM_NAVS[np.code.upper()] = np
    except Exception:
        pass


def save_custom_nav(nav: NavPoint) -> NavPoint:
    key = nav.code.strip().upper()
    cleaned = NavPoint(
        code=key,
        name=nav.name.strip() or key,
        lat=float(nav.lat),
        lon=float(nav.lon),
        elevation_ft=int(nav.elevation_ft),
        kind=nav.kind.upper(),
        fir=nav.fir.upper() if nav.fir else None,
    )
    CUSTOM_NAVS[key] = cleaned
    _CUSTOM_NAV_FILE.write_text(
        json.dumps([asdict(v) for v in CUSTOM_NAVS.values()], indent=2),
        encoding="utf-8",
    )
    return cleaned


def list_all_nav_points() -> list[NavPoint]:
    merged: dict[str, NavPoint] = {}
    merged.update(FIRS)
    merged.update(WAYPOINTS)
    merged.update(AIRPORTS)
    merged.update(CUSTOM_NAVS)
    return sorted(merged.values(), key=lambda x: (x.kind, x.code))


def resolve_nav_point(code: str) -> NavPoint | None:
    """Resolve an airport, FIR, or waypoint/navaid code (including custom user fixes)."""
    key = code.strip().upper()
    return CUSTOM_NAVS.get(key) or AIRPORTS.get(key) or WAYPOINTS.get(key) or FIRS.get(key)


_load_custom_navs()
