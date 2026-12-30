"""Persistence and lifecycle service functions for NOTAMs, versions, embeddings, and flights."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.engines.embeddings import embed_text
from app.engines.monitor_engine import reanalyze_monitored_flights, ws_manager
from app.engines.parser import parse_notam_text
from app.engines.route_engine import build_flight_profile
from app.models import (
    Alert,
    Flight,
    FlightWaypoint,
    Notam,
    NotamEmbedding,
    NotamGeometry,
    NotamRelationship,
    NotamVersion,
)
from app.schemas import FlightCreateRequest


def _notam_to_dict(notam: Notam, geom: NotamGeometry | None = None) -> dict[str, Any]:
    return {
        "id": notam.id,
        "notam_number": notam.notam_number,
        "series": notam.series,
        "notam_type": notam.notam_type,
        "referenced_notam_number": notam.referenced_notam_number,
        "location_code": notam.location_code,
        "fir_code": notam.fir_code,
        "q_code": notam.q_code,
        "traffic": notam.traffic,
        "purpose": notam.purpose,
        "scope": notam.scope,
        "raw_text": notam.raw_text,
        "description": notam.description,
        "decoded_text": notam.decoded_text,
        "restriction_type": notam.restriction_type,
        "affected_facility": notam.affected_facility,
        "operational_state": notam.operational_state,
        "effective_start": notam.effective_start,
        "effective_end": notam.effective_end,
        "is_permanent": notam.is_permanent,
        "schedule": notam.schedule,
        "lower_altitude_ft": notam.lower_altitude_ft,
        "upper_altitude_ft": notam.upper_altitude_ft,
        "vertical_reference": notam.vertical_reference,
        "source": notam.source,
        "status": notam.status,
        "center_lat": geom.center_lat if geom else None,
        "center_lon": geom.center_lon if geom else None,
        "radius_nm": geom.radius_nm if geom else None,
        "created_at": notam.created_at,
        "updated_at": notam.updated_at,
    }


def persist_parsed_notam(
    db: Session, parsed: dict[str, Any], trigger_monitoring: bool = True
) -> tuple[Notam, list[Alert]]:
    """Save a parsed NOTAM, its geometry, embedding, initial version, and lifecycle updates."""
    notam_type = parsed.get("notam_type", "N")
    initial_status = "CANCELLED" if notam_type == "C" else "ACTIVE"

    notam = Notam(
        notam_number=parsed["notam_number"],
        series=parsed.get("series"),
        notam_type=notam_type,
        referenced_notam_number=parsed.get("referenced_notam_number"),
        location_code=parsed["location_code"],
        fir_code=parsed.get("fir_code"),
        q_code=parsed.get("q_code"),
        traffic=parsed.get("traffic"),
        purpose=parsed.get("purpose"),
        scope=parsed.get("scope"),
        raw_text=parsed["raw_text"],
        description=parsed.get("description"),
        decoded_text=parsed.get("decoded_text"),
        restriction_type=parsed.get("restriction_type", "OTHER"),
        affected_facility=parsed.get("affected_facility"),
        operational_state=parsed.get("operational_state"),
        effective_start=parsed.get("effective_start"),
        effective_end=parsed.get("effective_end"),
        is_permanent=bool(parsed.get("is_permanent", False)),
        schedule=parsed.get("schedule"),
        lower_altitude_ft=parsed.get("lower_altitude_ft"),
        upper_altitude_ft=parsed.get("upper_altitude_ft"),
        vertical_reference=parsed.get("vertical_reference", "AMSL"),
        source=parsed.get("source", "MANUAL_UPLOAD"),
        status=initial_status,
    )
    db.add(notam)
    db.flush()

    if parsed.get("center_lat") is not None and parsed.get("center_lon") is not None:
        geom = NotamGeometry(
            notam_id=notam.id,
            geometry_wkt=parsed.get("geometry_wkt"),
            center_lat=parsed.get("center_lat"),
            center_lon=parsed.get("center_lon"),
            radius_nm=parsed.get("radius_nm"),
            geometry_source=parsed.get("geometry_source", "Q_LINE"),
        )
        db.add(geom)

    vec, model_name = embed_text(
        f"{notam.location_code} {notam.affected_facility or ''} {notam.description or notam.raw_text}"
    )
    db.add(
        NotamEmbedding(
            notam_id=notam.id,
            embedding_json=json.dumps(vec),
            model_name=model_name,
        )
    )

    version = NotamVersion(
        notam_id=notam.id,
        version_number=1,
        previous_version_id=None,
        raw_text_snapshot=notam.raw_text,
        status=notam.status,
    )
    db.add(version)
    db.flush()

    # Lifecycle updates for NOTAMR (Replace) and NOTAMC (Cancel)
    change_kind = "NEW"
    ref_num = notam.referenced_notam_number
    if notam_type in {"R", "C"} and ref_num:
        target = (
            db.query(Notam)
            .filter(Notam.notam_number == ref_num, Notam.id != notam.id)
            .order_by(Notam.created_at.desc())
            .first()
        )
        if target:
            new_target_status = "SUPERSEDED" if notam_type == "R" else "CANCELLED"
            change_kind = "REPLACED" if notam_type == "R" else "CANCELLED"
            target.status = new_target_status
            target.updated_at = datetime.now(timezone.utc)

            prev_v = (
                db.query(NotamVersion)
                .filter(NotamVersion.notam_id == target.id)
                .order_by(NotamVersion.version_number.desc())
                .first()
            )
            next_v_num = (prev_v.version_number + 1) if prev_v else 1
            db.add(
                NotamVersion(
                    notam_id=target.id,
                    version_number=next_v_num,
                    previous_version_id=prev_v.id if prev_v else None,
                    raw_text_snapshot=notam.raw_text,
                    status=new_target_status,
                )
            )
            db.add(
                NotamRelationship(
                    notam_a_id=notam.id,
                    notam_b_id=target.id,
                    relationship_type="REPLACEMENT" if notam_type == "R" else "CANCELLATION",
                    similarity_score=1.0,
                    confidence=1.0,
                    explanation=f"{notam.notam_number} ({notam_type}) {new_target_status.lower()} {target.notam_number}.",
                )
            )

    db.commit()
    db.refresh(notam)

    alerts: list[Alert] = []
    if trigger_monitoring:
        alerts = reanalyze_monitored_flights(db, trigger_notam=notam, change_kind=change_kind)

    return notam, alerts


def ingest_raw_notam_texts(
    db: Session, raw_texts: list[str], source: str = "MANUAL_UPLOAD", trigger_monitoring: bool = True
) -> tuple[list[Notam], list[Alert]]:
    """Parse and persist a list of raw NOTAM strings."""
    created_notams: list[Notam] = []
    created_alerts: list[Alert] = []
    for raw in raw_texts:
        if not raw.strip():
            continue
        parsed = parse_notam_text(raw, source=source)
        notam, alerts = persist_parsed_notam(
            db, parsed, trigger_monitoring=trigger_monitoring
        )
        created_notams.append(notam)
        created_alerts.extend(alerts)
    return created_notams, created_alerts


def create_flight_record(db: Session, payload: FlightCreateRequest) -> Flight:
    """Resolve waypoints, compute route LineString, and save Flight + FlightWaypoint rows."""
    waypoints_data, route_wkt = build_flight_profile(
        departure=payload.departure,
        destination=payload.destination,
        route_codes=payload.route,
        departure_time=payload.departure_time,
        arrival_time=payload.arrival_time,
        cruise_altitude_ft=payload.cruise_altitude_ft,
    )
    route_str = " ".join(wp["waypoint_code"] for wp in waypoints_data)
    flight = Flight(
        flight_number=payload.flight_number.strip().upper(),
        departure_icao=payload.departure.strip().upper(),
        destination_icao=payload.destination.strip().upper(),
        alternate_icao=payload.alternate.strip().upper() if payload.alternate else None,
        departure_time=payload.departure_time,
        arrival_time=payload.arrival_time,
        planned_cruise_altitude_ft=payload.cruise_altitude_ft,
        route_string=route_str,
        route_geometry_wkt=route_wkt,
    )
    db.add(flight)
    db.flush()

    for wp in waypoints_data:
        db.add(
            FlightWaypoint(
                flight_id=flight.id,
                sequence_no=wp["sequence_no"],
                waypoint_code=wp["waypoint_code"],
                latitude=wp["latitude"],
                longitude=wp["longitude"],
                altitude_ft=wp["altitude_ft"],
                estimated_time=wp["estimated_time"],
            )
        )

    db.commit()
    db.refresh(flight)
    return flight
