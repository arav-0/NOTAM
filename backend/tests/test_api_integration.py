"""End-to-end API integration tests covering all endpoints with an isolated SQLite DB."""

from fastapi.testclient import TestClient

from app.main import app


def test_full_api_workflow():
    with TestClient(app) as client:
        # 1. Health check
        r = client.get("/api/v1/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

        # 2. Bootstrap demo scenario
        r = client.post("/api/v1/demo/bootstrap")
        assert r.status_code == 200
        boot = r.json()
        flight_id = boot["flight"]["id"]
        assert boot["notams_loaded"] == 10
        assert boot["analysis_summary"]["relevant_notams"] >= 3
        assert boot["analysis_summary"]["potential_conflicts"] >= 1

        # 3. Flight endpoints
        assert client.get(f"/api/v1/flights/{flight_id}").status_code == 200
        assert client.get(f"/api/v1/flights/{flight_id}/impacts").status_code == 200
        assert client.get(f"/api/v1/flights/{flight_id}/risk").status_code == 200
        map_data = client.get(f"/api/v1/flights/{flight_id}/map").json()
        assert len(map_data["route_coordinates"]) >= 2

        # 4. Lifecycle history check (A1008/26 replaced by A1009/26)
        notams = client.get("/api/v1/notams").json()
        a1008 = next(n for n in notams if n["notam_number"] == "A1008/26")
        assert a1008["status"] == "SUPERSEDED"
        hist = client.get(f"/api/v1/notams/{a1008['id']}/history").json()
        assert len(hist) >= 2

        # 5. Simulate live monitoring NOTAM arrival and verify alert creation
        sim = client.post("/api/v1/demo/simulate-new-notam").json()
        assert sim["alerts_generated"] >= 1
        alerts = client.get(f"/api/v1/alerts?flight_id={flight_id}").json()
        assert len(alerts) >= 1

        # 6. Monitor start / stop
        assert client.post("/api/v1/monitor/start", json={"flight_id": flight_id, "poll_interval_seconds": 30}).status_code == 200
        assert client.post("/api/v1/monitor/stop", json={"flight_id": flight_id}).status_code == 200

        # 7. Presets, Custom NOTAM, Custom NavPoint, and Settings
        presets = client.get("/api/v1/demo/presets").json()
        assert len(presets) >= 4
        assert client.post("/api/v1/demo/bootstrap?preset_id=vobl_vidp_6e512").status_code == 200

        custom_nav = client.post(
            "/api/v1/navpoints",
            json={
                "code": "MYTST",
                "name": "Custom Test Fix",
                "lat": 24.5,
                "lon": 75.5,
                "elevation_ft": 500,
                "kind": "WAYPOINT",
            },
        )
        assert custom_nav.status_code == 200

        custom_notam = client.post(
            "/api/v1/notams/custom",
            json={
                "notam_number": "C9999/26",
                "location_code": "VIDP",
                "restriction_type": "RUNWAY_CLOSURE",
                "affected_facility": "RUNWAY_09_27",
                "operational_state": "CLOSED",
                "description": "RWY 09/27 CLSD CUSTOM TEST.",
                "effective_start": "2026-11-30T05:00:00Z",
                "effective_end": "2026-11-30T14:00:00Z",
                "radius_nm": 5.0,
            },
        )
        assert custom_notam.status_code == 200

        bad_flight = client.post(
            "/api/v1/flights",
            json={
                "flight_number": "AI999",
                "departure": "VIDP",
                "destination": "VABB",
                "departure_time": "2026-11-30T08:00:00Z",
                "arrival_time": "2026-11-30T06:00:00Z",
                "cruise_altitude_ft": 90000,
                "route": ["VIDP", "VABB"],
            },
        )
        assert bad_flight.status_code == 422

        assert client.get("/api/v1/settings").status_code == 200
