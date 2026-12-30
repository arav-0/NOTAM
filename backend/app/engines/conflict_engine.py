"""Engine D: Aviation Event Representation & Cross-NOTAM Conflict Detection."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from app.engines.route_engine import haversine_nm

_INCOMPATIBLE_STATE_PAIRS: set[frozenset[str]] = {
    frozenset({"CLOSED", "OPEN"}),
    frozenset({"CLOSED", "RESTRICTED"}),
    frozenset({"CLOSED", "CAUTION"}),
    frozenset({"UNSERVICEABLE", "OPEN"}),
    frozenset({"UNAVAILABLE", "OPEN"}),
    frozenset({"ACTIVE", "DEACTIVATED"}),
    frozenset({"ACTIVE", "COMPLETED"}),
}

_SUPPORTED_CONFLICT_CATEGORIES = {
    "RUNWAY_CLOSURE",
    "RUNWAY_RESTRICTION",
    "TAXIWAY_CLOSURE",
    "AIRPORT_CLOSURE",
    "AIRSPACE_RESTRICTION",
    "NAVIGATION_AID_UNSERVICEABLE",
}


def _utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _intervals_overlap(a: Any, b: Any) -> bool:
    if a.is_permanent or b.is_permanent:
        return True
    s1, e1 = _utc(a.effective_start), _utc(a.effective_end)
    s2, e2 = _utc(b.effective_start), _utc(b.effective_end)
    if not s1 or not s2 or not e1 or not e2:
        return True
    return s1 <= e2 and e1 >= s2


def _has_exception(a: Any, b: Any) -> str | None:
    """Apply aviation exception rules (e.g., partial runway work vs full closure, different traffic classes)."""
    desc_a = (a.description or a.raw_text or "").upper()
    desc_b = (b.description or b.raw_text or "").upper()

    # Different traffic scopes (e.g., VFR vs IFR only) may not contradict
    if a.traffic and b.traffic and set(a.traffic).isdisjoint(set(b.traffic)):
        return "Different target traffic classes (e.g., IFR vs VFR)"

    # Explicit partial/portion exception when one is a partial restriction & the other isn't contradicting open status
    if ("PORTION" in desc_a or "FIRST 500M" in desc_a) and ("PORTION" in desc_b or "LAST" in desc_b):
        return "Notices apply to non-overlapping portions of the facility"

    # Non-overlapping declared hours inside schedule (e.g., HJ vs HN)
    sched_a = (a.schedule or "").upper()
    sched_b = (b.schedule or "").upper()
    if ("HJ" in sched_a and "HN" in sched_b) or ("HN" in sched_a and "HJ" in sched_b):
        return "Non-overlapping operating schedules (daytime HJ vs nighttime HN)"

    # Explicit declared-distance restriction vs open without full closure
    if re.search(r"\bCANCEL|\bCNL", desc_a) or re.search(r"\bCANCEL|\bCNL", desc_b):
        return "Lifecycle cancellation notice handled by versioning"

    return None


def to_event_representation(notam: Any) -> dict[str, Any]:
    """Convert a NOTAM record into an aviation-specific structured event dictionary."""
    return {
        "notam_id": notam.id,
        "notam_number": notam.notam_number,
        "location": (notam.location_code or "").upper(),
        "facility": (notam.affected_facility or "GENERAL").upper(),
        "event": notam.restriction_type,
        "state": (notam.operational_state or "UNKNOWN").upper(),
        "start": notam.effective_start.isoformat() if notam.effective_start else None,
        "end": notam.effective_end.isoformat() if notam.effective_end else None,
    }


def detect_conflicts(
    notams: list[Any],
    geometries_by_notam: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Compare active NOTAMs pairwise to identify contradictory operational conditions."""
    geometries_by_notam = geometries_by_notam or {}
    active = [n for n in notams if n.status == "ACTIVE" and n.notam_type != "C"]
    conflicts: list[dict[str, Any]] = []

    for i in range(len(active)):
        for j in range(i + 1, len(active)):
            a = active[i]
            b = active[j]

            # Skip replacement pair already handled by lifecycle
            if a.referenced_notam_number == b.notam_number or b.referenced_notam_number == a.notam_number:
                continue

            if (
                a.restriction_type not in _SUPPORTED_CONFLICT_CATEGORIES
                and b.restriction_type not in _SUPPORTED_CONFLICT_CATEGORIES
            ):
                continue

            ev_a = to_event_representation(a)
            ev_b = to_event_representation(b)

            same_location = ev_a["location"] == ev_b["location"]
            # Also check spatial overlap if same FIR
            geom_a = geometries_by_notam.get(a.id)
            geom_b = geometries_by_notam.get(b.id)
            spatial_close = same_location
            if not spatial_close and geom_a and geom_b and geom_a.center_lat and geom_b.center_lat:
                d_nm = haversine_nm(
                    geom_a.center_lat, geom_a.center_lon, geom_b.center_lat, geom_b.center_lon
                )
                spatial_close = d_nm <= ((geom_a.radius_nm or 5.0) + (geom_b.radius_nm or 5.0))

            if not spatial_close:
                continue

            # Compare affected facility (allow AERODROME closure vs RUNWAY open at same location)
            fac_a = ev_a["facility"]
            fac_b = ev_b["facility"]
            same_facility = fac_a == fac_b
            aerodrome_vs_rwy = (
                (fac_a.startswith("AERODROME_") and fac_b.startswith("RUNWAY_"))
                or (fac_b.startswith("AERODROME_") and fac_a.startswith("RUNWAY_"))
            )
            if not (same_facility or aerodrome_vs_rwy):
                continue

            if not _intervals_overlap(a, b):
                continue

            state_pair = frozenset({ev_a["state"], ev_b["state"]})
            if state_pair not in _INCOMPATIBLE_STATE_PAIRS:
                continue

            exception_reason = _has_exception(a, b)
            if exception_reason:
                continue

            conflicts.append(
                {
                    "notam_a_id": a.id,
                    "notam_a_number": a.notam_number,
                    "notam_b_id": b.id,
                    "notam_b_number": b.notam_number,
                    "relationship_type": "CONFLICT",
                    "similarity_score": None,
                    "confidence": 0.92 if same_facility else 0.85,
                    "explanation": (
                        f"Potential operational conflict at {ev_a['location']} for {fac_a} / {fac_b}: "
                        f"{a.notam_number} states {ev_a['state']} while {b.notam_number} states {ev_b['state']} "
                        f"during an overlapping validity period."
                    ),
                }
            )

    return conflicts
