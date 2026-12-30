"""Complete REST API endpoints for NOTAM Intelligence (Section 6.1 + Demo + Evaluation)."""

from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.config import settings
from app.data.aviation_nav import NavPoint, list_all_nav_points, resolve_nav_point, save_custom_nav
from app.data.presets import PRESETS
from app.database import get_db
from app.engines.conflict_engine import detect_conflicts
from app.engines.dedup_engine import detect_duplicates_and_lifecycle
from app.engines.llm_explainer import generate_explanation
from app.engines.monitor_engine import (
    analyse_flight_db,
    monitoring_manager,
    ws_manager,
)
from app.engines.parser import build_circle_polygon_wkt, parse_notam_text, split_raw_notams
from app.engines.route_engine import evaluate_notam_against_flight
from app.models import (
    Alert,
    Flight,
    FlightNotamImpact,
    FlightWaypoint,
    Notam,
    NotamEmbedding,
    NotamGeometry,
    NotamRelationship,
    NotamVersion,
)
from app.schemas import (
    AlertOut,
    ConflictRequest,
    CustomNavPointRequest,
    CustomNotamCreateRequest,
    DedupRequest,
    FlightAnalysisResponse,
    FlightCreateRequest,
    FlightOut,
    IngestRequest,
    MapResponse,
    MonitorRequest,
    NotamOut,
    NotamVersionOut,
    ParsedNotamOut,
    ParseNotamRequest,
    RelationshipOut,
    SettingsUpdateRequest,
)
from app.services import (
    _notam_to_dict,
    create_flight_record,
    ingest_raw_notam_texts,
    persist_parsed_notam,
)

router = APIRouter(prefix="/api/v1", tags=["NOTAM Intelligence"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict[str, Any]:
    notam_count = db.query(Notam).count()
    flight_count = db.query(Flight).count()
    alert_count = db.query(Alert).filter(Alert.is_read.is_(False)).count()
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "database_backend": "sqlite" if settings.database_url.startswith("sqlite") else "postgresql",
        "llm_provider": settings.llm_provider,
        "embedding_provider": settings.embedding_provider,
        "counts": {
            "notams": notam_count,
            "flights": flight_count,
            "unread_alerts": alert_count,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.post("/notams/parse", response_model=ParsedNotamOut)
def parse_notam(req: ParseNotamRequest, db: Session = Depends(get_db)):
    parsed = parse_notam_text(req.raw_text, source=req.source)
    if req.save:
        persist_parsed_notam(db, parsed, trigger_monitoring=True)
    return parsed


@router.post("/notams/upload")
async def upload_notams(
    file: UploadFile | None = File(default=None),
    raw_text: str | None = Form(default=None),
    source: str = Form(default="MANUAL_UPLOAD"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    raw_items: list[str] = []
    if file is not None:
        content = (await file.read()).decode("utf-8", errors="ignore")
        fname = (file.filename or "").lower()
        if fname.endswith(".json"):
            data = json.loads(content)
            items = data if isinstance(data, list) else data.get("notams", [])
            for item in items:
                if isinstance(item, str):
                    raw_items.append(item)
                elif isinstance(item, dict) and item.get("raw_text"):
                    raw_items.append(item["raw_text"])
        else:
            raw_items.extend(split_raw_notams(content))

    if raw_text:
        raw_items.extend(split_raw_notams(raw_text))

    if not raw_items:
        raise HTTPException(status_code=400, detail="No NOTAM text or file content provided.")

    created, alerts = ingest_raw_notam_texts(db, raw_items, source=source)
    if alerts:
        await ws_manager.broadcast(
            {"event": "alerts_created", "count": len(alerts), "source": source}
        )
    return {
        "uploaded_count": len(created),
        "alerts_generated": len(alerts),
        "notams": [{"id": n.id, "notam_number": n.notam_number, "location_code": n.location_code, "restriction_type": n.restriction_type} for n in created],
    }


@router.post("/notams/ingest")
async def ingest_notams(req: IngestRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    if not req.raw_notams:
        # Built-in simulated AAI feed sample when empty list is triggered
        req.raw_notams = [
            (
                "A4410/26 NOTAMN\n"
                "Q) VIDF/QMRLC/IV/NBO/A /000/999/2834N07706E005\n"
                "A) VIDP B) 2611300400 C) 2611301000\n"
                "E) RWY 11R/29L CLSD DUE TO RUBBER REMOVAL AND MAINT."
            ),
            (
                "B2219/26 NOTAMN\n"
                "Q) VABF/QRTCA/IV/BO/W /280/400/2211N07419E025\n"
                "A) VABF B) 2611300530 C) 2611300930\n"
                "E) TEMPO RESTRICTED AREA TRA-WEST ACT BTN FL280 AND FL400 DUE MIL EXER.\n"
                "F) FL280 G) FL400"
            ),
        ]

    created, alerts = ingest_raw_notam_texts(db, req.raw_notams, source=req.source)
    if alerts:
        await ws_manager.broadcast(
            {"event": "alerts_created", "count": len(alerts), "source": req.source}
        )
    return {
        "source": req.source,
        "ingested_count": len(created),
        "alerts_generated": len(alerts),
        "notam_ids": [n.id for n in created],
    }


@router.get("/notams", response_model=list[NotamOut])
def list_notams(
    location: str | None = None,
    category: str | None = None,
    status: str | None = None,
    q: str | None = None,
    limit: int = 200,
    db: Session = Depends(get_db),
):
    query = db.query(Notam)
    if location:
        query = query.filter(Notam.location_code == location.strip().upper())
    if category:
        query = query.filter(Notam.restriction_type == category.strip().upper())
    if status:
        query = query.filter(Notam.status == status.strip().upper())
    if q:
        like_term = f"%{q.strip()}%"
        query = query.filter(
            (Notam.raw_text.ilike(like_term))
            | (Notam.notam_number.ilike(like_term))
            | (Notam.decoded_text.ilike(like_term))
        )
    notams = query.order_by(Notam.created_at.desc()).limit(limit).all()
    geoms = {g.notam_id: g for g in db.query(NotamGeometry).all()}
    return [_notam_to_dict(n, geoms.get(n.id)) for n in notams]


@router.get("/notams/{notam_id}", response_model=NotamOut)
def get_notam(notam_id: str, db: Session = Depends(get_db)):
    notam = db.query(Notam).filter(Notam.id == notam_id).first()
    if not notam:
        raise HTTPException(status_code=404, detail="NOTAM not found.")
    geom = db.query(NotamGeometry).filter(NotamGeometry.notam_id == notam.id).first()
    return _notam_to_dict(notam, geom)


@router.get("/notams/{notam_id}/history", response_model=list[NotamVersionOut])
def get_notam_history(notam_id: str, db: Session = Depends(get_db)):
    notam = db.query(Notam).filter(Notam.id == notam_id).first()
    if not notam:
        raise HTTPException(status_code=404, detail="NOTAM not found.")
    return (
        db.query(NotamVersion)
        .filter(NotamVersion.notam_id == notam_id)
        .order_by(NotamVersion.version_number.asc())
        .all()
    )


@router.post("/flights", response_model=FlightOut)
def create_flight(req: FlightCreateRequest, db: Session = Depends(get_db)):
    try:
        return create_flight_record(db, req)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/flights", response_model=list[FlightOut])
def list_flights(db: Session = Depends(get_db)):
    return db.query(Flight).order_by(Flight.created_at.desc()).all()


@router.get("/flights/{flight_id}", response_model=FlightOut)
def get_flight(flight_id: str, db: Session = Depends(get_db)):
    flight = db.query(Flight).filter(Flight.id == flight_id).first()
    if not flight:
        raise HTTPException(status_code=404, detail="Flight not found.")
    return flight


@router.post("/flights/{flight_id}/analyse", response_model=FlightAnalysisResponse)
def analyse_flight(flight_id: str, db: Session = Depends(get_db)):
    flight = db.query(Flight).filter(Flight.id == flight_id).first()
    if not flight:
        raise HTTPException(status_code=404, detail="Flight not found.")
    return analyse_flight_db(db, flight)


@router.get("/flights/{flight_id}/impacts")
def get_flight_impacts(
    flight_id: str, relevant_only: bool = False, db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    flight = db.query(Flight).filter(Flight.id == flight_id).first()
    if not flight:
        raise HTTPException(status_code=404, detail="Flight not found.")
    impacts = (
        db.query(FlightNotamImpact)
        .filter(FlightNotamImpact.flight_id == flight_id)
        .order_by(FlightNotamImpact.relevance_score.desc())
        .all()
    )
    notam_map = {n.id: n for n in db.query(Notam).all()}
    out: list[dict[str, Any]] = []
    for imp in impacts:
        n = notam_map.get(imp.notam_id)
        if not n:
            continue
        if relevant_only and not (imp.spatial_overlap and imp.temporal_overlap):
            continue
        out.append(
            {
                "id": imp.id,
                "notam_id": imp.notam_id,
                "notam_number": n.notam_number,
                "location_code": n.location_code,
                "category": n.restriction_type,
                "status": n.status,
                "spatial_overlap": imp.spatial_overlap,
                "vertical_overlap": imp.vertical_overlap,
                "temporal_overlap": imp.temporal_overlap,
                "minimum_distance_nm": imp.minimum_distance_nm,
                "estimated_entry_time": imp.estimated_entry_time,
                "estimated_exit_time": imp.estimated_exit_time,
                "relevance_score": imp.relevance_score,
                "priority": imp.priority,
                "explanation": imp.explanation,
                "raw_text": n.raw_text,
                "decoded_text": n.decoded_text,
            }
        )
    return out


@router.get("/flights/{flight_id}/risk")
def get_flight_risk(flight_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    impacts = get_flight_impacts(flight_id, relevant_only=False, db=db)
    summary = {"CRITICAL": 0, "HIGH": 0, "MODERATE": 0, "LOW": 0}
    for imp in impacts:
        if imp["spatial_overlap"] and imp["temporal_overlap"] and imp["status"] == "ACTIVE":
            summary[imp["priority"]] = summary.get(imp["priority"], 0) + 1
    top_risks = [
        i
        for i in impacts
        if i["spatial_overlap"] and i["temporal_overlap"] and i["status"] == "ACTIVE"
    ][:20]
    return {
        "flight_id": flight_id,
        "summary": summary,
        "top_risks": top_risks,
    }


@router.get("/flights/{flight_id}/map", response_model=MapResponse)
def get_flight_map(flight_id: str, db: Session = Depends(get_db)):
    flight = db.query(Flight).filter(Flight.id == flight_id).first()
    if not flight:
        raise HTTPException(status_code=404, detail="Flight not found.")

    route_coords = [[wp.latitude, wp.longitude] for wp in flight.waypoints]
    impacts = {
        imp.notam_id: imp
        for imp in db.query(FlightNotamImpact)
        .filter(FlightNotamImpact.flight_id == flight_id)
        .all()
    }
    geoms = {g.notam_id: g for g in db.query(NotamGeometry).all()}
    notams = db.query(Notam).all()

    overlays: list[dict[str, Any]] = []
    for n in notams:
        g = geoms.get(n.id)
        if not g or g.center_lat is None or g.center_lon is None:
            continue
        imp = impacts.get(n.id)
        overlays.append(
            {
                "notam_id": n.id,
                "notam_number": n.notam_number,
                "location_code": n.location_code,
                "category": n.restriction_type,
                "status": n.status,
                "center_lat": g.center_lat,
                "center_lon": g.center_lon,
                "radius_nm": g.radius_nm or 5.0,
                "priority": imp.priority if imp else "LOW",
                "relevance_score": imp.relevance_score if imp else 0.0,
                "spatial_overlap": imp.spatial_overlap if imp else False,
                "vertical_overlap": imp.vertical_overlap if imp else False,
                "temporal_overlap": imp.temporal_overlap if imp else False,
                "explanation": imp.explanation if imp else n.decoded_text,
            }
        )

    return {
        "flight": {
            "id": flight.id,
            "flight_number": flight.flight_number,
            "departure_icao": flight.departure_icao,
            "destination_icao": flight.destination_icao,
            "planned_cruise_altitude_ft": flight.planned_cruise_altitude_ft,
            "departure_time": flight.departure_time,
            "arrival_time": flight.arrival_time,
        },
        "route_coordinates": route_coords,
        "waypoints": flight.waypoints,
        "notam_overlays": overlays,
    }


@router.post("/intelligence/deduplicate", response_model=list[RelationshipOut])
def run_deduplication(
    req: DedupRequest | None = None, db: Session = Depends(get_db)
):
    req = req or DedupRequest()
    query = db.query(Notam)
    if req.notam_ids:
        query = query.filter(Notam.id.in_(req.notam_ids))
    notams = query.all()

    emb_rows = db.query(NotamEmbedding).all()
    emb_map = {e.notam_id: json.loads(e.embedding_json) for e in emb_rows}

    rels = detect_duplicates_and_lifecycle(
        notams,
        embeddings_map=emb_map,
        strong_threshold=req.strong_threshold,
        possible_threshold=req.possible_threshold,
        related_threshold=req.related_threshold,
    )

    # Refresh persisted dedup/related relationships
    db.query(NotamRelationship).filter(
        NotamRelationship.relationship_type.in_(
            ["EXACT_DUPLICATE", "SEMANTIC_DUPLICATE", "RELATED"]
        )
    ).delete(synchronize_session=False)

    saved: list[RelationshipOut] = []
    for r in rels:
        if r["relationship_type"] in {"EXACT_DUPLICATE", "SEMANTIC_DUPLICATE", "RELATED"}:
            obj = NotamRelationship(
                notam_a_id=r["notam_a_id"],
                notam_b_id=r["notam_b_id"],
                relationship_type=r["relationship_type"],
                similarity_score=r["similarity_score"],
                confidence=r["confidence"],
                explanation=r["explanation"],
            )
            db.add(obj)
            db.flush()
            r_id = obj.id
        else:
            r_id = f"lifecycle-{r['notam_a_id'][:8]}-{r['notam_b_id'][:8]}"

        saved.append(RelationshipOut(id=r_id, **r))

    db.commit()
    return saved


@router.post("/intelligence/conflicts", response_model=list[RelationshipOut])
def run_conflict_detection(
    req: ConflictRequest | None = None, db: Session = Depends(get_db)
):
    req = req or ConflictRequest()
    query = db.query(Notam)
    if req.notam_ids:
        query = query.filter(Notam.id.in_(req.notam_ids))
    notams = query.all()
    geom_map = {g.notam_id: g for g in db.query(NotamGeometry).all()}

    conflicts = detect_conflicts(notams, geom_map)

    db.query(NotamRelationship).filter(
        NotamRelationship.relationship_type == "CONFLICT"
    ).delete(synchronize_session=False)

    saved: list[RelationshipOut] = []
    for c in conflicts:
        obj = NotamRelationship(
            notam_a_id=c["notam_a_id"],
            notam_b_id=c["notam_b_id"],
            relationship_type="CONFLICT",
            similarity_score=c["similarity_score"],
            confidence=c["confidence"],
            explanation=c["explanation"],
        )
        db.add(obj)
        db.flush()
        saved.append(RelationshipOut(id=obj.id, **c))

    db.commit()
    return saved


@router.post("/monitor/start")
async def start_monitoring(req: MonitorRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    flight = db.query(Flight).filter(Flight.id == req.flight_id).first()
    if not flight:
        raise HTTPException(status_code=404, detail="Flight not found.")
    flight.is_monitored = True
    db.commit()
    monitoring_manager.start(flight.id, interval_seconds=req.poll_interval_seconds)
    return {
        "flight_id": flight.id,
        "flight_number": flight.flight_number,
        "is_monitored": True,
        "poll_interval_seconds": req.poll_interval_seconds,
    }


@router.post("/monitor/stop")
async def stop_monitoring(req: MonitorRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    flight = db.query(Flight).filter(Flight.id == req.flight_id).first()
    if not flight:
        raise HTTPException(status_code=404, detail="Flight not found.")
    flight.is_monitored = False
    db.commit()
    monitoring_manager.stop(flight.id)
    return {
        "flight_id": flight.id,
        "flight_number": flight.flight_number,
        "is_monitored": False,
    }


@router.get("/alerts", response_model=list[AlertOut])
def get_alerts(
    flight_id: str | None = None, unread_only: bool = False, db: Session = Depends(get_db)
):
    query = db.query(Alert)
    if flight_id:
        query = query.filter(Alert.flight_id == flight_id)
    if unread_only:
        query = query.filter(Alert.is_read.is_(False))
    return query.order_by(Alert.created_at.desc()).limit(200).all()


@router.post("/alerts/{alert_id}/read")
def mark_alert_read(alert_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")
    alert.is_read = True
    db.commit()
    return {"id": alert.id, "is_read": True}


@router.get("/demo/presets")
def list_demo_presets() -> list[dict[str, Any]]:
    return [
        {
            "id": p["id"],
            "title": p["title"],
            "description": p["description"],
            "flight_number": p["flight"]["flight_number"],
            "departure": p["flight"]["departure"],
            "destination": p["flight"]["destination"],
            "cruise_altitude_ft": p["flight"]["cruise_altitude_ft"],
        }
        for p in PRESETS.values()
    ]


@router.post("/demo/bootstrap")
def bootstrap_demo_scenario(
    preset_id: str = "vidp_vabb_ai202", db: Session = Depends(get_db)
) -> dict[str, Any]:
    """Load one of the built-in aviation scenario presets and run full analysis."""
    preset = PRESETS.get(preset_id)
    if not preset:
        raise HTTPException(status_code=404, detail=f"Unknown preset_id '{preset_id}'.")

    db.query(Alert).delete()
    db.query(FlightNotamImpact).delete()
    db.query(NotamRelationship).delete()
    db.query(NotamVersion).delete()
    db.query(NotamEmbedding).delete()
    db.query(NotamGeometry).delete()
    db.query(Notam).delete()
    db.query(FlightWaypoint).delete()
    db.query(Flight).delete()
    db.commit()

    raw_items: list[str]
    if preset["raw_notams"] is None:
        sample_file = (
            Path(__file__).resolve().parents[3]
            / "datasets"
            / "sample_real_format_notams.txt"
        )
        if sample_file.exists():
            raw_items = split_raw_notams(sample_file.read_text(encoding="utf-8"))
        else:
            raw_items = [
                "A1001/26 NOTAMN\nQ) VIDF/QMRLC/IV/NBO/A /000/999/2834N07706E005\nA) VIDP B) 2611300400 C) 2611301200\nE) RWY 09/27 CLSD DUE TO WIP.",
            ]
    else:
        raw_items = list(preset["raw_notams"])

    created_notams, _ = ingest_raw_notam_texts(
        db, raw_items, source=f"PRESET_{preset_id.upper()}", trigger_monitoring=False
    )

    f_cfg = preset["flight"]
    flight = create_flight_record(db, FlightCreateRequest(**f_cfg))
    flight.is_monitored = True
    db.commit()

    analysis = analyse_flight_db(db, flight)
    dedup_rels = run_deduplication(DedupRequest(), db)
    conflict_rels = run_conflict_detection(ConflictRequest(), db)

    return {
        "message": f"Preset '{preset['title']}' loaded and analysed.",
        "preset_id": preset_id,
        "flight": {"id": flight.id, "flight_number": flight.flight_number},
        "notams_loaded": len(created_notams),
        "analysis_summary": {
            "total_notams": analysis["total_notams"],
            "relevant_notams": analysis["relevant_notams"],
            "critical": analysis["critical"],
            "high": analysis["high"],
            "moderate": analysis["moderate"],
            "low": analysis["low"],
            "potential_conflicts": len(conflict_rels),
            "dedup_and_lifecycle_links": len(dedup_rels),
        },
    }


@router.post("/notams/custom", response_model=NotamOut)
async def create_custom_notam(
    req: CustomNotamCreateRequest, db: Session = Depends(get_db)
):
    """Create and persist a structured custom NOTAM directly from user form fields."""
    loc = req.location_code.strip().upper()
    lat, lon = req.center_lat, req.center_lon
    geom_source = "CUSTOM_COORDS"
    if lat is None or lon is None:
        nav = resolve_nav_point(loc)
        if nav:
            lat, lon = nav.lat, nav.lon
            geom_source = "NAV_LOOKUP_FALLBACK"

    radius = req.radius_nm or 5.0
    wkt = build_circle_polygon_wkt(lat, lon, radius) if (lat is not None and lon is not None) else None
    raw_text = (
        f"{req.notam_number.upper()} NOTAM{req.notam_type}"
        + (f" {req.referenced_notam_number.upper()}" if req.referenced_notam_number else "")
        + f"\nA) {loc} B) {req.effective_start.strftime('%y%m%d%H%M')} "
        + f"C) {'PERM' if req.is_permanent or not req.effective_end else req.effective_end.strftime('%y%m%d%H%M')}\n"
        + f"E) {req.description.strip()}"
    )
    parsed_dict: dict[str, Any] = {
        "notam_number": req.notam_number.strip().upper(),
        "series": req.notam_number.strip().upper()[0] if req.notam_number[0].isalpha() else None,
        "notam_type": req.notam_type,
        "referenced_notam_number": req.referenced_notam_number.strip().upper() if req.referenced_notam_number else None,
        "location_code": loc,
        "fir_code": None,
        "q_code": req.q_code.strip().upper() if req.q_code else None,
        "q_code_meaning": req.restriction_type.replace("_", " ").title(),
        "traffic": "IV",
        "purpose": "NBO",
        "scope": "A",
        "raw_text": raw_text,
        "description": req.description.strip(),
        "restriction_type": req.restriction_type,
        "affected_facility": req.affected_facility.strip().upper(),
        "operational_state": req.operational_state.strip().upper(),
        "effective_start": req.effective_start,
        "effective_end": None if req.is_permanent else req.effective_end,
        "is_permanent": req.is_permanent,
        "schedule": None,
        "lower_altitude_ft": req.lower_altitude_ft,
        "upper_altitude_ft": req.upper_altitude_ft,
        "vertical_reference": req.vertical_reference,
        "center_lat": lat,
        "center_lon": lon,
        "radius_nm": radius,
        "geometry_wkt": wkt,
        "geometry_source": geom_source,
        "source": req.source,
    }
    parsed_dict["decoded_text"] = generate_explanation(parsed_dict)
    notam, alerts = persist_parsed_notam(db, parsed_dict, trigger_monitoring=True)
    if alerts:
        await ws_manager.broadcast(
            {"event": "alerts_created", "count": len(alerts), "source": req.source}
        )
    geom = db.query(NotamGeometry).filter(NotamGeometry.notam_id == notam.id).first()
    return _notam_to_dict(notam, geom)


@router.get("/navpoints")
def get_navpoints() -> list[dict[str, Any]]:
    return [
        {
            "code": n.code,
            "name": n.name,
            "lat": n.lat,
            "lon": n.lon,
            "elevation_ft": n.elevation_ft,
            "kind": n.kind,
            "fir": n.fir,
        }
        for n in list_all_nav_points()
    ]


@router.post("/navpoints")
def add_custom_navpoint(req: CustomNavPointRequest) -> dict[str, Any]:
    saved = save_custom_nav(
        NavPoint(
            code=req.code,
            name=req.name,
            lat=req.lat,
            lon=req.lon,
            elevation_ft=req.elevation_ft,
            kind=req.kind,
            fir=req.fir,
        )
    )
    return {
        "code": saved.code,
        "name": saved.name,
        "lat": saved.lat,
        "lon": saved.lon,
        "elevation_ft": saved.elevation_ft,
        "kind": saved.kind,
        "fir": saved.fir,
    }


def _mask(val: str) -> str:
    if not val:
        return ""
    if len(val) <= 8:
        return "*" * len(val)
    return val[:4] + "*" * (len(val) - 8) + val[-4:]


@router.get("/settings")
def get_provider_settings() -> dict[str, Any]:
    return {
        "llm_provider": settings.llm_provider,
        "has_gemini_api_key": bool(settings.gemini_api_key),
        "gemini_api_key_masked": _mask(settings.gemini_api_key),
        "has_openai_api_key": bool(settings.openai_api_key),
        "openai_api_key_masked": _mask(settings.openai_api_key),
        "map_tile_url": settings.map_tile_url,
        "has_map_api_key": bool(settings.map_api_key),
        "map_api_key_masked": _mask(settings.map_api_key),
    }


@router.post("/settings")
def update_provider_settings(req: SettingsUpdateRequest) -> dict[str, Any]:
    updates: dict[str, str] = {"LLM_PROVIDER": req.llm_provider}
    if req.gemini_api_key is not None and req.gemini_api_key.strip():
        updates["GEMINI_API_KEY"] = req.gemini_api_key.strip()
    if req.openai_api_key is not None and req.openai_api_key.strip():
        updates["OPENAI_API_KEY"] = req.openai_api_key.strip()
    if req.map_tile_url is not None:
        updates["MAP_TILE_URL"] = req.map_tile_url.strip()
    if req.map_api_key is not None and req.map_api_key.strip():
        updates["MAP_API_KEY"] = req.map_api_key.strip()
    settings.save_to_env_file(updates)
    return {"status": "saved", **get_provider_settings()}


@router.post("/demo/simulate-new-notam")
async def simulate_live_notam_event(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Simulate a new enroute airspace restriction arriving during active flight monitoring."""
    ts = datetime.now(timezone.utc).strftime("%H%M")
    raw = (
        f"B9{ts}/26 NOTAMN\n"
        "Q) VABF/QRTCA/IV/BO/W /300/380/2317N07720E035\n"
        "A) VABF B) 2611300530 C) 2611301030\n"
        "E) TEMPO RESTRICTED AREA TRA-BHOPAL ACT BTN FL300 AND FL380 DUE MIL EXER.\n"
        "F) FL300 G) FL380"
    )
    created, alerts = ingest_raw_notam_texts(
        db, [raw], source="LIVE_MONITOR_SIMULATOR", trigger_monitoring=True
    )
    if alerts:
        await ws_manager.broadcast(
            {
                "event": "new_operational_alert",
                "alerts": [{"id": a.id, "severity": a.severity, "message": a.message} for a in alerts],
            }
        )
    return {
        "simulated_notam": created[0].notam_number if created else None,
        "alerts_generated": len(alerts),
        "messages": [a.message for a in alerts],
    }


@router.get("/evaluation/metrics")
def run_dataset_evaluation() -> dict[str, Any]:
    """Evaluate Parser, Route Intersection, Dedup, and Conflict Detection on the 330-NOTAM dataset."""
    dataset_path = (
        Path(__file__).resolve().parents[3] / "datasets" / "synthetic_notams_330.json"
    )
    if not dataset_path.exists():
        raise HTTPException(status_code=404, detail="Synthetic 330-NOTAM dataset not found.")

    records = json.loads(dataset_path.read_text(encoding="utf-8"))
    t0 = time.perf_counter()

    parsed_records = []
    field_correct = 0
    category_correct = 0
    for rec in records:
        p = parse_notam_text(rec["raw_text"], source="SYNTHETIC_EVAL")
        parsed_records.append((rec, p))
        if p["location_code"] == rec["location"] and p["notam_number"] != "UNKNOWN":
            field_correct += 1
        if p["restriction_type"] == rec["expected_category"]:
            category_correct += 1

    # Lightweight objects for dedup & conflict evaluation
    class _Obj:
        def __init__(self, r, p):
            self.id = r["notam_id"]
            self.notam_number = p["notam_number"]
            self.notam_type = p["notam_type"]
            self.referenced_notam_number = p["referenced_notam_number"]
            self.location_code = p["location_code"]
            self.fir_code = p["fir_code"]
            self.restriction_type = p["restriction_type"]
            self.affected_facility = p["affected_facility"]
            self.operational_state = p["operational_state"]
            self.description = p["description"]
            self.raw_text = p["raw_text"]
            self.effective_start = p["effective_start"]
            self.effective_end = p["effective_end"]
            self.is_permanent = p["is_permanent"]
            self.schedule = p["schedule"]
            self.traffic = p["traffic"]
            self.status = "ACTIVE"

    objs = [_Obj(r, p) for r, p in parsed_records]
    rels = detect_duplicates_and_lifecycle(objs)
    predicted_dup_ids = set()
    for rel in rels:
        if rel["relationship_type"] in {"EXACT_DUPLICATE", "SEMANTIC_DUPLICATE"}:
            predicted_dup_ids.add(rel["notam_a_id"])
            predicted_dup_ids.add(rel["notam_b_id"])

    true_dup_ids = {r["notam_id"] for r in records if r.get("is_duplicate")}
    dup_tp = len(predicted_dup_ids & true_dup_ids)
    dup_prec = dup_tp / len(predicted_dup_ids) if predicted_dup_ids else 0.0
    dup_rec = dup_tp / len(true_dup_ids) if true_dup_ids else 0.0
    dup_f1 = (2 * dup_prec * dup_rec / (dup_prec + dup_rec)) if (dup_prec + dup_rec) else 0.0

    conflicts = detect_conflicts(objs)
    predicted_conf_ids = set()
    for c in conflicts:
        predicted_conf_ids.add(c["notam_a_id"])
        predicted_conf_ids.add(c["notam_b_id"])
    true_conf_ids = {r["notam_id"] for r in records if r.get("expected_conflict")}
    conf_tp = len(predicted_conf_ids & true_conf_ids)
    conf_prec = conf_tp / len(predicted_conf_ids) if predicted_conf_ids else 0.0
    conf_rec = conf_tp / len(true_conf_ids) if true_conf_ids else 0.0

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)

    return {
        "dataset_size": len(records),
        "elapsed_ms": elapsed_ms,
        "metrics": {
            "field_extraction_accuracy": round(field_correct / len(records), 4),
            "category_classification_accuracy": round(category_correct / len(records), 4),
            "dedup_precision": round(dup_prec, 4),
            "dedup_recall": round(dup_rec, 4),
            "dedup_f1": round(dup_f1, 4),
            "conflict_precision": round(conf_prec, 4),
            "conflict_recall": round(conf_rec, 4),
            "relationships_detected": len(rels),
            "conflicts_detected": len(conflicts),
        },
    }
