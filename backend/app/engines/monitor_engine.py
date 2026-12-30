"""Continuous Monitoring Engine: scheduled polling, change detection, reanalysis, and WebSocket alerts."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

from fastapi import WebSocket
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import (
    Alert,
    Flight,
    FlightNotamImpact,
    Notam,
    NotamGeometry,
)
from app.engines.conflict_engine import detect_conflicts
from app.engines.risk_engine import score_notam_impact
from app.engines.route_engine import evaluate_notam_against_flight


class WebSocketManager:
    def __init__(self) -> None:
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, payload: dict[str, Any]) -> None:
        dead: list[WebSocket] = []
        for conn in self.active_connections:
            try:
                await conn.send_json(payload)
            except Exception:
                dead.append(conn)
        for conn in dead:
            self.disconnect(conn)


ws_manager = WebSocketManager()


def analyse_flight_db(db: Session, flight: Flight) -> dict[str, Any]:
    """Run Engine B + Engine E + Engine D across all NOTAMs for a flight and persist impacts."""
    notams = db.query(Notam).all()
    geoms = db.query(NotamGeometry).all()
    geom_map = {g.notam_id: g for g in geoms}

    # Mark expired NOTAMs automatically against current time
    now = datetime.now(timezone.utc)
    for n in notams:
        if n.status == "ACTIVE" and not n.is_permanent and n.effective_end is not None:
            end_utc = (
                n.effective_end.replace(tzinfo=timezone.utc)
                if n.effective_end.tzinfo is None
                else n.effective_end.astimezone(timezone.utc)
            )
            if end_utc < now and flight.departure_time and (
                flight.departure_time.replace(tzinfo=timezone.utc)
                if flight.departure_time.tzinfo is None
                else flight.departure_time.astimezone(timezone.utc)
            ) > end_utc:
                pass  # Keep ACTIVE for historical/scenario flights while comparing against flight window

    # Clear previous impacts for fresh analysis
    db.query(FlightNotamImpact).filter(FlightNotamImpact.flight_id == flight.id).delete()
    db.flush()

    results: list[dict[str, Any]] = []
    counts = {"CRITICAL": 0, "HIGH": 0, "MODERATE": 0, "LOW": 0}
    relevant_count = 0

    for n in notams:
        geom = geom_map.get(n.id)
        intersection = evaluate_notam_against_flight(n, geom, flight, flight.waypoints)
        score, priority, explanation = score_notam_impact(n, intersection, flight)

        is_relevant = (
            n.status == "ACTIVE"
            and intersection.spatial_overlap
            and intersection.temporal_overlap
            and (intersection.vertical_overlap or intersection.is_terminal_airport_match)
        )
        if is_relevant:
            relevant_count += 1
            counts[priority] = counts.get(priority, 0) + 1

        impact = FlightNotamImpact(
            flight_id=flight.id,
            notam_id=n.id,
            spatial_overlap=intersection.spatial_overlap,
            vertical_overlap=intersection.vertical_overlap,
            temporal_overlap=intersection.temporal_overlap,
            minimum_distance_nm=intersection.minimum_distance_nm,
            estimated_entry_time=intersection.estimated_entry_time,
            estimated_exit_time=intersection.estimated_exit_time,
            relevance_score=score,
            priority=priority,
            explanation=explanation,
        )
        db.add(impact)

        if is_relevant:
            results.append(
                {
                    "notam_id": n.id,
                    "notam_number": n.notam_number,
                    "location_code": n.location_code,
                    "category": n.restriction_type,
                    "affected_facility": n.affected_facility,
                    "operational_state": n.operational_state,
                    "spatial_overlap": intersection.spatial_overlap,
                    "vertical_overlap": intersection.vertical_overlap,
                    "temporal_overlap": intersection.temporal_overlap,
                    "minimum_distance_nm": intersection.minimum_distance_nm,
                    "estimated_entry_time": intersection.estimated_entry_time,
                    "estimated_exit_time": intersection.estimated_exit_time,
                    "relevance_score": score,
                    "priority": priority,
                    "explanation": explanation,
                    "raw_text": n.raw_text,
                    "decoded_text": n.decoded_text,
                }
            )

    results.sort(key=lambda x: x["relevance_score"], reverse=True)
    conflicts = detect_conflicts(notams, geom_map)
    db.commit()

    return {
        "flight_id": flight.id,
        "flight_number": flight.flight_number,
        "analysis_status": "completed",
        "total_notams": len(notams),
        "relevant_notams": relevant_count,
        "critical": counts["CRITICAL"],
        "high": counts["HIGH"],
        "moderate": counts["MODERATE"],
        "low": counts["LOW"],
        "potential_conflicts": len(conflicts),
        "results": results,
    }


def reanalyze_monitored_flights(
    db: Session, trigger_notam: Notam | None = None, change_kind: str = "NEW"
) -> list[Alert]:
    """Re-evaluate all actively monitored flights when NOTAM state changes."""
    monitored = db.query(Flight).filter(Flight.is_monitored.is_(True)).all()
    created_alerts: list[Alert] = []

    for flight in monitored:
        prev_relevant = (
            db.query(FlightNotamImpact)
            .filter(
                FlightNotamImpact.flight_id == flight.id,
                FlightNotamImpact.spatial_overlap.is_(True),
                FlightNotamImpact.temporal_overlap.is_(True),
            )
            .count()
        )
        summary = analyse_flight_db(db, flight)
        new_relevant = summary["relevant_notams"]

        if trigger_notam is not None:
            impacted = any(r["notam_id"] == trigger_notam.id for r in summary["results"])
            if impacted or new_relevant != prev_relevant or change_kind in {"CANCELLED", "REPLACED"}:
                severity = "HIGH"
                for r in summary["results"]:
                    if r["notam_id"] == trigger_notam.id:
                        severity = r["priority"]
                        break
                msg = (
                    f"Flight {flight.flight_number}: {change_kind} NOTAM {trigger_notam.notam_number} "
                    f"({trigger_notam.restriction_type} at {trigger_notam.location_code}). "
                    f"Relevant NOTAM count changed from {prev_relevant} to {new_relevant}."
                )
                alert = Alert(
                    flight_id=flight.id,
                    notam_id=trigger_notam.id,
                    alert_type=change_kind,
                    severity=severity,
                    message=msg,
                )
                db.add(alert)
                created_alerts.append(alert)

    db.commit()
    return created_alerts


class MonitoringLoopManager:
    def __init__(self) -> None:
        self._tasks: dict[str, asyncio.Task] = {}

    def start(self, flight_id: str, interval_seconds: int = 30) -> None:
        if flight_id in self._tasks and not self._tasks[flight_id].done():
            return

        async def _loop() -> None:
            while True:
                await asyncio.sleep(interval_seconds)
                db = SessionLocal()
                try:
                    flight = db.query(Flight).filter(Flight.id == flight_id).first()
                    if not flight or not flight.is_monitored:
                        break
                    summary = analyse_flight_db(db, flight)
                    await ws_manager.broadcast(
                        {
                            "event": "monitoring_heartbeat",
                            "flight_id": flight_id,
                            "flight_number": flight.flight_number,
                            "relevant_notams": summary["relevant_notams"],
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }
                    )
                finally:
                    db.close()

        self._tasks[flight_id] = asyncio.create_task(_loop())

    def stop(self, flight_id: str) -> None:
        task = self._tasks.pop(flight_id, None)
        if task and not task.done():
            task.cancel()

    def stop_all(self) -> None:
        for fid in list(self._tasks.keys()):
            self.stop(fid)


monitoring_manager = MonitoringLoopManager()
