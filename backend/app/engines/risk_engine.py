"""Engine E: Explainable Operational Relevance Ranking & Hard-Alert Overrides."""

from __future__ import annotations

from typing import Any

from app.engines.route_engine import IntersectionResult

_CATEGORY_IMPORTANCE: dict[str, float] = {
    "AIRPORT_CLOSURE": 100.0,
    "RUNWAY_CLOSURE": 95.0,
    "AIRSPACE_RESTRICTION": 82.0,
    "NAVIGATION_AID_UNSERVICEABLE": 78.0,
    "RUNWAY_RESTRICTION": 72.0,
    "COMMUNICATION_OUTAGE": 65.0,
    "LIGHTING_UNSERVICEABLE": 58.0,
    "TEMPORARY_OBSTACLE": 55.0,
    "TAXIWAY_CLOSURE": 45.0,
    "OTHER": 30.0,
}


def classify_priority(score: float) -> str:
    if score >= 80.0:
        return "CRITICAL"
    if score >= 60.0:
        return "HIGH"
    if score >= 30.0:
        return "MODERATE"
    return "LOW"


def score_notam_impact(
    notam: Any,
    intersection: IntersectionResult,
    flight: Any,
) -> tuple[float, str, str]:
    """Calculate weighted operational relevance score R = 0.35S + 0.25T + 0.20V + 0.20O + overrides."""
    # Spatial component S (0-100)
    if intersection.is_terminal_airport_match:
        s_score = 100.0
    elif intersection.spatial_overlap:
        s_score = 95.0
    elif intersection.minimum_distance_nm is not None:
        if intersection.minimum_distance_nm <= 10.0:
            s_score = 65.0
        elif intersection.minimum_distance_nm <= 25.0:
            s_score = 35.0
        else:
            s_score = 5.0
    else:
        s_score = 0.0

    # Temporal component T (0-100)
    t_score = 100.0 if intersection.temporal_overlap else 10.0

    # Vertical component V (0-100)
    v_score = 100.0 if intersection.vertical_overlap else 10.0

    # Operational importance O (0-100)
    o_score = _CATEGORY_IMPORTANCE.get(notam.restriction_type, 30.0)

    # Inactive/cancelled/superseded NOTAMs drop relevance
    if notam.status != "ACTIVE" or notam.notam_type == "C":
        score = 5.0
        priority = "LOW"
        explanation = (
            f"Priority: LOW | Status is {notam.status} (type {notam.notam_type}). "
            f"Retained for audit trail. Evidence: NOTAM {notam.notam_number}."
        )
        return score, priority, explanation

    raw_score = 0.35 * s_score + 0.25 * t_score + 0.20 * v_score + 0.20 * o_score

    # Hard-alert rules (prevent critical terminal hazards from being suppressed)
    hard_override_reason: str | None = None
    loc = (notam.location_code or "").upper()
    dep = flight.departure_icao.upper()
    dest = flight.destination_icao.upper()

    if (
        loc in {dep, dest}
        and notam.restriction_type in {"AIRPORT_CLOSURE", "RUNWAY_CLOSURE"}
        and intersection.temporal_overlap
    ):
        raw_score = max(raw_score, 92.0)
        hard_override_reason = f"Hard-alert rule: {notam.restriction_type} at planned airport {loc} during flight window."
    elif (
        loc in {dep, dest}
        and notam.restriction_type == "NAVIGATION_AID_UNSERVICEABLE"
        and intersection.temporal_overlap
    ):
        raw_score = max(raw_score, 74.0)
        hard_override_reason = f"Hard-alert rule: Approach/navigation facility unserviceable at {loc}."
    elif (
        intersection.spatial_overlap
        and intersection.vertical_overlap
        and intersection.temporal_overlap
        and notam.restriction_type == "AIRSPACE_RESTRICTION"
    ):
        raw_score = max(raw_score, 78.0)

    # Dampen score if all 3 overlap dimensions do not hold simultaneously
    if not (intersection.spatial_overlap and intersection.temporal_overlap):
        raw_score = min(raw_score, 39.0)
    elif not intersection.vertical_overlap and not intersection.is_terminal_airport_match:
        raw_score = min(raw_score, 45.0)

    final_score = round(min(100.0, max(0.0, raw_score)), 2)
    priority = classify_priority(final_score)

    # Evidence-based explanation
    overlap_dims = []
    if intersection.spatial_overlap:
        overlap_dims.append("spatial route")
    if intersection.vertical_overlap:
        overlap_dims.append("vertical altitude profile")
    if intersection.temporal_overlap:
        overlap_dims.append("temporal flight window")

    dim_summary = ", ".join(overlap_dims) if overlap_dims else "no direct 3D+T overlap"
    time_window = ""
    if intersection.estimated_entry_time and intersection.estimated_exit_time:
        time_window = (
            f" Estimated passage: {intersection.estimated_entry_time.strftime('%H:%M UTC')}"
            f" to {intersection.estimated_exit_time.strftime('%H:%M UTC')}."
        )
    dist_info = (
        f" Minimum distance: {intersection.minimum_distance_nm:.1f} NM."
        if intersection.minimum_distance_nm is not None
        else ""
    )
    override_txt = f" {hard_override_reason}" if hard_override_reason else ""

    explanation = (
        f"Priority: {priority} (score {final_score:.1f}/100) — "
        f"{notam.restriction_type.replace('_', ' ').title()} at {loc} ({notam.affected_facility or 'GENERAL'}). "
        f"Matches: {dim_summary}.{time_window}{dist_info}{override_txt} "
        f"Evidence: NOTAM {notam.notam_number} E-field: \"{ (notam.description or notam.raw_text)[:140] }\""
    )
    return final_score, priority, explanation
