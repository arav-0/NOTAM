"""Unit tests for Engine E (Risk Ranking) and Continuous Monitoring."""

from datetime import datetime, timezone
from types import SimpleNamespace

from app.engines.parser import parse_notam_text
from app.engines.risk_engine import score_notam_impact
from app.engines.route_engine import IntersectionResult


def test_hard_alert_rule_departure_runway_closure_is_critical():
    p = parse_notam_text(
        "A1001/26 NOTAMN\nQ) VIDF/QMRLC/IV/NBO/A /000/999/2834N07706E005\n"
        "A) VIDP B) 2611300400 C) 2611301200\nE) RWY 09/27 CLSD DUE TO WIP."
    )
    notam = SimpleNamespace(**p, status="ACTIVE")
    flight = SimpleNamespace(departure_icao="VIDP", destination_icao="VABB")
    inter = IntersectionResult(
        spatial_overlap=True,
        vertical_overlap=True,
        temporal_overlap=True,
        minimum_distance_nm=0.0,
        estimated_entry_time=datetime(2026, 11, 30, 5, 30, tzinfo=timezone.utc),
        estimated_exit_time=datetime(2026, 11, 30, 6, 20, tzinfo=timezone.utc),
        is_terminal_airport_match=True,
        overlap_notes=[],
    )
    score, priority, explanation = score_notam_impact(notam, inter, flight)
    assert score >= 90.0
    assert priority == "CRITICAL"
    assert "A1001/26" in explanation
    assert "Hard-alert rule" in explanation
