"""Unit tests for Engine B: 3D + Temporal Route Intersection."""

from datetime import datetime, timezone
from types import SimpleNamespace

from app.engines.parser import parse_notam_text
from app.engines.route_engine import build_flight_profile, evaluate_notam_against_flight


def _make_flight_and_wps():
    dep_t = datetime(2026, 11, 30, 6, 0, tzinfo=timezone.utc)
    arr_t = datetime(2026, 11, 30, 8, 15, tzinfo=timezone.utc)
    wps_data, _ = build_flight_profile(
        "VIDP",
        "VABB",
        ["VIDP", "SAM", "DOKET", "BPL", "BISET", "OPABA", "VABB"],
        dep_t,
        arr_t,
        35000,
    )
    flight = SimpleNamespace(
        departure_icao="VIDP",
        destination_icao="VABB",
        alternate_icao="VAAH",
        departure_time=dep_t,
        arrival_time=arr_t,
        planned_cruise_altitude_ft=35000,
    )
    wps = [SimpleNamespace(**w) for w in wps_data]
    return flight, wps


def _notam_and_geom(raw: str):
    p = parse_notam_text(raw)
    notam = SimpleNamespace(**p, status="ACTIVE")
    geom = SimpleNamespace(
        geometry_wkt=p["geometry_wkt"],
        center_lat=p["center_lat"],
        center_lon=p["center_lon"],
        radius_nm=p["radius_nm"],
    )
    return notam, geom


def test_enroute_airspace_3d_time_overlap():
    flight, wps = _make_flight_and_wps()
    notam, geom = _notam_and_geom(
        "A1005/26 NOTAMN\n"
        "Q) VABF/QRTCA/IV/BO/W /280/390/2525N07533E030\n"
        "A) VABF B) 2611300530 C) 2611300930\n"
        "E) TEMPO RESTRICTED AREA TRA-DOKET ACT BTN FL280 AND FL390.\n"
        "F) FL280 G) FL390"
    )
    res = evaluate_notam_against_flight(notam, geom, flight, wps)
    assert res.spatial_overlap is True
    assert res.vertical_overlap is True
    assert res.temporal_overlap is True
    assert res.estimated_entry_time is not None
    assert res.estimated_exit_time is not None


def test_enroute_low_altitude_no_vertical_overlap():
    flight, wps = _make_flight_and_wps()
    notam, geom = _notam_and_geom(
        "A1006/26 NOTAMN\n"
        "Q) VABF/QWPCA/IV/M/W /000/050/2210N07419E005\n"
        "A) VABF B) 2611300500 C) 2611301100\n"
        "E) PARACHUTE JUMPING EXER IN BISET ZONE SFC TO 5000FT AGL.\n"
        "F) SFC G) 5000FT AGL"
    )
    res = evaluate_notam_against_flight(notam, geom, flight, wps)
    assert res.spatial_overlap is True
    assert res.vertical_overlap is False
    assert res.temporal_overlap is True


def test_far_away_airport_no_spatial_overlap():
    flight, wps = _make_flight_and_wps()
    notam, geom = _notam_and_geom(
        "A1010/26 NOTAMN\n"
        "Q) VECF/QRDCA/IV/BO/W /000/400/2239N08827E020\n"
        "A) VECC B) 2611300100 C) 2611301500\n"
        "E) DANGER AREA VE-D42 ACT SFC TO FL400.\n"
        "F) SFC G) FL400"
    )
    res = evaluate_notam_against_flight(notam, geom, flight, wps)
    assert res.spatial_overlap is False
    assert res.minimum_distance_nm > 400
