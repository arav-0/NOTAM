"""Engine B: Geodesic 3D + Temporal Route Segmentation & Intersection Engine."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from shapely import wkt as shapely_wkt
from shapely.geometry import LineString, Point

from app.data.aviation_nav import AIRPORTS, NavPoint, resolve_nav_point

EARTH_RADIUS_NM = 3440.065


def haversine_nm(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two WGS84 points in nautical miles."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return EARTH_RADIUS_NM * c


def point_to_segment_distance_nm(
    plat: float, plon: float, alat: float, alon: float, blat: float, blon: float
) -> tuple[float, float]:
    """Return (minimum distance in NM from P to segment A->B, fraction t in [0,1])."""
    cos_lat = max(math.cos(math.radians((alat + blat) / 2.0)), 0.1)
    ax, ay = alon * 60.0 * cos_lat, alat * 60.0
    bx, by = blon * 60.0 * cos_lat, blat * 60.0
    px, py = plon * 60.0 * cos_lat, plat * 60.0

    dx, dy = bx - ax, by - ay
    seg_len_sq = dx * dx + dy * dy
    if seg_len_sq == 0.0:
        return haversine_nm(plat, plon, alat, alon), 0.0
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / seg_len_sq))
    proj_lon = alon + t * (blon - alon)
    proj_lat = alat + t * (blat - alat)
    return haversine_nm(plat, plon, proj_lat, proj_lon), t


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def build_flight_profile(
    departure: str,
    destination: str,
    route_codes: list[str],
    departure_time: datetime,
    arrival_time: datetime,
    cruise_altitude_ft: int,
) -> tuple[list[dict[str, Any]], str]:
    """Resolve waypoints and generate altitude + estimated passage time profile."""
    dep_code = departure.strip().upper()
    dest_code = destination.strip().upper()
    dep_time = _ensure_utc(departure_time) or datetime.now(timezone.utc)
    arr_time = _ensure_utc(arrival_time) or (dep_time + timedelta(hours=2))
    if arr_time <= dep_time:
        arr_time = dep_time + timedelta(hours=1)

    raw_chain = [dep_code]
    for code in route_codes:
        c = code.strip().upper()
        if c and c not in (raw_chain[-1],):
            raw_chain.append(c)
    if raw_chain[-1] != dest_code:
        raw_chain.append(dest_code)

    resolved: list[NavPoint] = []
    for code in raw_chain:
        nav = resolve_nav_point(code)
        if nav is not None:
            resolved.append(nav)

    if len(resolved) < 2:
        raise ValueError(
            f"Unable to resolve departure ({dep_code}) and destination ({dest_code}) coordinates."
        )

    # Calculate cumulative distances for realistic time & climb/descent profiling
    seg_dists: list[float] = [0.0]
    total_dist = 0.0
    for i in range(1, len(resolved)):
        d = haversine_nm(
            resolved[i - 1].lat, resolved[i - 1].lon, resolved[i].lat, resolved[i].lon
        )
        total_dist += max(d, 1.0)
        seg_dists.append(total_dist)

    total_seconds = (arr_time - dep_time).total_seconds()
    dep_elev = AIRPORTS.get(dep_code).elevation_ft if dep_code in AIRPORTS else 0
    dest_elev = AIRPORTS.get(dest_code).elevation_ft if dest_code in AIRPORTS else 0

    waypoints: list[dict[str, Any]] = []
    for idx, nav in enumerate(resolved):
        frac = seg_dists[idx] / total_dist if total_dist > 0 else 0.0
        est_time = dep_time + timedelta(seconds=total_seconds * frac)
        if idx == 0:
            alt_ft = dep_elev
        elif idx == len(resolved) - 1:
            alt_ft = dest_elev
        elif frac < 0.15:
            alt_ft = int(dep_elev + (cruise_altitude_ft - dep_elev) * (frac / 0.15))
        elif frac > 0.85:
            alt_ft = int(dest_elev + (cruise_altitude_ft - dest_elev) * ((1.0 - frac) / 0.15))
        else:
            alt_ft = cruise_altitude_ft

        waypoints.append(
            {
                "sequence_no": idx,
                "waypoint_code": nav.code,
                "latitude": nav.lat,
                "longitude": nav.lon,
                "altitude_ft": alt_ft,
                "estimated_time": est_time,
            }
        )

    line = LineString([(wp["longitude"], wp["latitude"]) for wp in waypoints])
    return waypoints, line.wkt


@dataclass
class IntersectionResult:
    spatial_overlap: bool
    vertical_overlap: bool
    temporal_overlap: bool
    minimum_distance_nm: float | None
    estimated_entry_time: datetime | None
    estimated_exit_time: datetime | None
    is_terminal_airport_match: bool
    overlap_notes: list[str]


def _normalize_notam_vertical_bounds(
    lower_ft: int | None,
    upper_ft: int | None,
    vertical_ref: str,
    location_code: str,
) -> tuple[int | None, int | None, str | None]:
    """Normalize NOTAM vertical bounds to AMSL/FL feet when safe, or flag incompatibility."""
    if lower_ft is None and upper_ft is None:
        return None, None, "NOTAM vertical limits unspecified"

    airport = AIRPORTS.get(location_code)
    terrain_elev = airport.elevation_ft if airport else 0

    if vertical_ref == "AGL":
        l_norm = (lower_ft + terrain_elev) if lower_ft is not None else None
        u_norm = (upper_ft + terrain_elev) if upper_ft is not None else None
        return l_norm, u_norm, f"AGL converted using {terrain_elev} ft field elevation"

    return lower_ft, upper_ft, None


def evaluate_notam_against_flight(
    notam: Any,
    geometry_record: Any | None,
    flight: Any,
    waypoints: list[Any],
) -> IntersectionResult:
    """Run independent Spatial, Vertical, and Temporal tests over segmented flight route."""
    notes: list[str] = []
    dep = flight.departure_icao.upper()
    dest = flight.destination_icao.upper()
    alt = (flight.alternate_icao or "").upper()
    loc = (notam.location_code or "").upper()
    is_terminal = loc in {dep, dest, alt}

    # Build route LineString
    route_coords = [(wp.longitude, wp.latitude) for wp in waypoints]
    route_line = LineString(route_coords) if len(route_coords) >= 2 else None

    # --- TEST 1: Spatial Intersection ---
    spatial_overlap = False
    min_distance_nm: float | None = None
    overlapping_segments: list[tuple[int, datetime, datetime]] = []

    notam_poly = None
    center_lat = geometry_record.center_lat if geometry_record else None
    center_lon = geometry_record.center_lon if geometry_record else None
    radius_nm = (geometry_record.radius_nm or 5.0) if geometry_record else 5.0

    if geometry_record and geometry_record.geometry_wkt:
        try:
            notam_poly = shapely_wkt.loads(geometry_record.geometry_wkt)
        except Exception:
            notam_poly = None

    if route_line is not None and notam_poly is not None:
        if route_line.intersects(notam_poly):
            spatial_overlap = True

    if center_lat is not None and center_lon is not None and len(waypoints) >= 2:
        best_dist = float("inf")
        for i in range(len(waypoints) - 1):
            w1 = waypoints[i]
            w2 = waypoints[i + 1]
            seg_line = LineString([(w1.longitude, w1.latitude), (w2.longitude, w2.latitude)])
            dist_center_nm, t_closest = point_to_segment_distance_nm(
                center_lat, center_lon, w1.latitude, w1.longitude, w2.latitude, w2.longitude
            )
            edge_dist = max(0.0, dist_center_nm - radius_nm)
            if edge_dist < best_dist:
                best_dist = edge_dist

            seg_hits = (
                (notam_poly is not None and seg_line.intersects(notam_poly))
                or dist_center_nm <= radius_nm
            )
            if seg_hits:
                spatial_overlap = True
                t1 = _ensure_utc(w1.estimated_time)
                t2 = _ensure_utc(w2.estimated_time)
                seg_dur = (t2 - t1).total_seconds()
                # Estimate entry/exit around closest approach
                seg_len_nm = max(
                    haversine_nm(w1.latitude, w1.longitude, w2.latitude, w2.longitude), 1.0
                )
                half_span_frac = min(0.5, (radius_nm / seg_len_nm))
                t_start_frac = max(0.0, t_closest - half_span_frac)
                t_end_frac = min(1.0, t_closest + half_span_frac)
                entry_t = t1 + timedelta(seconds=seg_dur * t_start_frac)
                exit_t = t1 + timedelta(seconds=seg_dur * t_end_frac)
                overlapping_segments.append((i, entry_t, exit_t))

        min_distance_nm = round(best_dist, 2)

    if is_terminal and not spatial_overlap:
        spatial_overlap = True
        min_distance_nm = 0.0
        notes.append(f"Terminal match at flight airport {loc}")

    # --- TEST 2: Vertical Intersection ---
    n_low, n_high, v_note = _normalize_notam_vertical_bounds(
        notam.lower_altitude_ft,
        notam.upper_altitude_ft,
        notam.vertical_reference or "AMSL",
        loc,
    )
    if v_note:
        notes.append(v_note)

    vertical_overlap = False
    if n_low is None and n_high is None:
        # Airport/runway/taxiway/navaid surface notices apply if terminal or surface-related
        if is_terminal or notam.restriction_type in {
            "RUNWAY_CLOSURE",
            "RUNWAY_RESTRICTION",
            "TAXIWAY_CLOSURE",
            "AIRPORT_CLOSURE",
            "NAVIGATION_AID_UNSERVICEABLE",
            "LIGHTING_UNSERVICEABLE",
            "COMMUNICATION_OUTAGE",
        }:
            vertical_overlap = True
            notes.append("Surface/terminal restriction applies to arrival or departure phase")
        else:
            vertical_overlap = False
            notes.append("No vertical limits specified; cannot confirm enroute altitude overlap")
    else:
        eff_low = n_low if n_low is not None else 0
        eff_high = n_high if n_high is not None else 99900
        # Check overlapping segments first, or full flight altitude envelope if terminal
        if overlapping_segments:
            for seg_idx, _, _ in overlapping_segments:
                f_low = min(waypoints[seg_idx].altitude_ft, waypoints[seg_idx + 1].altitude_ft)
                f_high = max(waypoints[seg_idx].altitude_ft, waypoints[seg_idx + 1].altitude_ft)
                if f_low <= eff_high and f_high >= eff_low:
                    vertical_overlap = True
                    break
        elif is_terminal:
            airport_elev = AIRPORTS.get(loc).elevation_ft if loc in AIRPORTS else 0
            f_low = airport_elev
            f_high = min(flight.planned_cruise_altitude_ft, airport_elev + 10000)
            vertical_overlap = f_low <= eff_high and f_high >= eff_low
        else:
            all_alts = [wp.altitude_ft for wp in waypoints]
            vertical_overlap = min(all_alts) <= eff_high and max(all_alts) >= eff_low

    # --- TEST 3: Temporal Intersection ---
    est_entry: datetime | None = None
    est_exit: datetime | None = None

    if overlapping_segments:
        est_entry = min(s[1] for s in overlapping_segments)
        est_exit = max(s[2] for s in overlapping_segments)
    elif is_terminal:
        dep_t = _ensure_utc(flight.departure_time)
        arr_t = _ensure_utc(flight.arrival_time)
        if loc == dep:
            est_entry = dep_t - timedelta(minutes=30)
            est_exit = dep_t + timedelta(minutes=20)
        elif loc == dest:
            est_entry = arr_t - timedelta(minutes=30)
            est_exit = arr_t + timedelta(minutes=30)
        else:
            est_entry = dep_t
            est_exit = arr_t
    else:
        est_entry = _ensure_utc(flight.departure_time)
        est_exit = _ensure_utc(flight.arrival_time)

    n_start = _ensure_utc(notam.effective_start)
    n_end = _ensure_utc(notam.effective_end)

    if notam.is_permanent:
        temporal_overlap = True if n_start is None else (est_exit >= n_start)
    elif n_start is None and n_end is None:
        temporal_overlap = True
        notes.append("NOTAM validity timestamps missing; conservatively treated as temporally active")
    elif n_start is not None and n_end is None:
        temporal_overlap = est_exit >= n_start
    elif n_start is None and n_end is not None:
        temporal_overlap = est_entry <= n_end
    else:
        temporal_overlap = (est_entry <= n_end) and (est_exit >= n_start)

    return IntersectionResult(
        spatial_overlap=spatial_overlap,
        vertical_overlap=vertical_overlap,
        temporal_overlap=temporal_overlap,
        minimum_distance_nm=min_distance_nm,
        estimated_entry_time=est_entry,
        estimated_exit_time=est_exit,
        is_terminal_airport_match=is_terminal,
        overlap_notes=notes,
    )
