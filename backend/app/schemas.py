"""Pydantic schemas for NOTAM parsing, flights, analysis, intelligence, and alerts."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


RestrictionCategory = Literal[
    "RUNWAY_CLOSURE",
    "RUNWAY_RESTRICTION",
    "TAXIWAY_CLOSURE",
    "AIRSPACE_RESTRICTION",
    "NAVIGATION_AID_UNSERVICEABLE",
    "COMMUNICATION_OUTAGE",
    "LIGHTING_UNSERVICEABLE",
    "TEMPORARY_OBSTACLE",
    "AIRPORT_CLOSURE",
    "OTHER",
]


class ParseNotamRequest(BaseModel):
    raw_text: str = Field(..., min_length=3, description="Raw ICAO or plain NOTAM text")
    source: str = Field(default="MANUAL_UPLOAD")
    save: bool = Field(default=False, description="Persist parsed NOTAM into database")


class ParsedNotamOut(BaseModel):
    notam_number: str
    series: str | None = None
    notam_type: str = "N"
    referenced_notam_number: str | None = None
    location_code: str
    fir_code: str | None = None
    q_code: str | None = None
    q_code_meaning: str | None = None
    traffic: str | None = None
    purpose: str | None = None
    scope: str | None = None
    raw_text: str
    description: str
    decoded_text: str
    restriction_type: str
    affected_facility: str | None = None
    operational_state: str | None = None
    effective_start: datetime | None = None
    effective_end: datetime | None = None
    is_permanent: bool = False
    schedule: str | None = None
    lower_altitude_ft: int | None = None
    upper_altitude_ft: int | None = None
    vertical_reference: str = "AMSL"
    center_lat: float | None = None
    center_lon: float | None = None
    radius_nm: float | None = None
    geometry_wkt: str | None = None
    geometry_source: str = "NONE"
    validation_warnings: list[str] = Field(default_factory=list)


class NotamOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    notam_number: str
    series: str | None = None
    notam_type: str
    referenced_notam_number: str | None = None
    location_code: str
    fir_code: str | None = None
    q_code: str | None = None
    traffic: str | None = None
    purpose: str | None = None
    scope: str | None = None
    raw_text: str
    description: str | None = None
    decoded_text: str | None = None
    restriction_type: str
    affected_facility: str | None = None
    operational_state: str | None = None
    effective_start: datetime | None = None
    effective_end: datetime | None = None
    is_permanent: bool
    schedule: str | None = None
    lower_altitude_ft: int | None = None
    upper_altitude_ft: int | None = None
    vertical_reference: str
    source: str
    status: str
    center_lat: float | None = None
    center_lon: float | None = None
    radius_nm: float | None = None
    created_at: datetime
    updated_at: datetime


class NotamVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    notam_id: str
    version_number: int
    previous_version_id: str | None = None
    raw_text_snapshot: str
    status: str
    recorded_at: datetime


class IngestRequest(BaseModel):
    source: str = Field(default="AAI_SIMULATED")
    raw_notams: list[str] = Field(default_factory=list)


class FlightCreateRequest(BaseModel):
    flight_number: str = Field(..., min_length=2, max_length=12, pattern=r"^[A-Za-z0-9\-]+$")
    departure: str = Field(..., min_length=3, max_length=8)
    destination: str = Field(..., min_length=3, max_length=8)
    alternate: str | None = Field(default=None, max_length=8)
    departure_time: datetime
    arrival_time: datetime
    cruise_altitude_ft: int = Field(..., ge=1000, le=60000)
    route: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_times(self) -> "FlightCreateRequest":
        if self.arrival_time <= self.departure_time:
            raise ValueError("arrival_time must be strictly after departure_time.")
        return self


class CustomNotamCreateRequest(BaseModel):
    notam_number: str = Field(..., min_length=3, max_length=30)
    notam_type: Literal["N", "R", "C"] = "N"
    referenced_notam_number: str | None = None
    location_code: str = Field(..., min_length=3, max_length=8)
    q_code: str | None = Field(default=None, max_length=10)
    restriction_type: RestrictionCategory = "OTHER"
    affected_facility: str = Field(default="GENERAL", min_length=2, max_length=60)
    operational_state: str = Field(default="CLOSED", min_length=2, max_length=40)
    description: str = Field(..., min_length=4, max_length=1000)
    effective_start: datetime
    effective_end: datetime | None = None
    is_permanent: bool = False
    lower_altitude_ft: int | None = Field(default=None, ge=0, le=99900)
    upper_altitude_ft: int | None = Field(default=None, ge=0, le=99900)
    vertical_reference: Literal["AMSL", "AGL", "FL", "SFC", "UNL"] = "AMSL"
    center_lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    center_lon: float | None = Field(default=None, ge=-180.0, le=180.0)
    radius_nm: float | None = Field(default=5.0, ge=0.5, le=500.0)
    source: str = "CUSTOM_ENTRY"


class CustomNavPointRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=10, pattern=r"^[A-Za-z0-9_]+$")
    name: str = Field(..., min_length=2, max_length=80)
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    elevation_ft: int = Field(default=0, ge=-1500, le=18000)
    kind: Literal["AIRPORT", "WAYPOINT", "NAVAID", "FIR"] = "WAYPOINT"
    fir: str | None = Field(default=None, max_length=6)


class SettingsUpdateRequest(BaseModel):
    llm_provider: Literal["template", "gemini", "openai"] = "template"
    gemini_api_key: str | None = None
    openai_api_key: str | None = None
    map_tile_url: str | None = None
    map_api_key: str | None = None


class FlightWaypointOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    sequence_no: int
    waypoint_code: str
    latitude: float
    longitude: float
    altitude_ft: int
    estimated_time: datetime


class FlightOut(BaseModel):
    id: str
    flight_number: str
    departure_icao: str
    destination_icao: str
    alternate_icao: str | None = None
    departure_time: datetime
    arrival_time: datetime
    planned_cruise_altitude_ft: int
    route_string: str
    is_monitored: bool
    waypoints: list[FlightWaypointOut] = Field(default_factory=list)
    created_at: datetime


class ImpactItemOut(BaseModel):
    notam_id: str
    notam_number: str
    location_code: str
    category: str
    affected_facility: str | None = None
    operational_state: str | None = None
    spatial_overlap: bool
    vertical_overlap: bool
    temporal_overlap: bool
    minimum_distance_nm: float | None = None
    estimated_entry_time: datetime | None = None
    estimated_exit_time: datetime | None = None
    relevance_score: float
    priority: str
    explanation: str
    raw_text: str
    decoded_text: str | None = None


class FlightAnalysisResponse(BaseModel):
    flight_id: str
    flight_number: str
    analysis_status: str = "completed"
    total_notams: int
    relevant_notams: int
    critical: int
    high: int
    moderate: int
    low: int
    potential_conflicts: int
    results: list[ImpactItemOut]


class RelationshipOut(BaseModel):
    id: str
    notam_a_id: str
    notam_a_number: str
    notam_b_id: str
    notam_b_number: str
    relationship_type: str
    similarity_score: float | None = None
    confidence: float | None = None
    explanation: str
    reviewed: bool = False


class DedupRequest(BaseModel):
    notam_ids: list[str] | None = None
    strong_threshold: float = 0.95
    possible_threshold: float = 0.85
    related_threshold: float = 0.70


class ConflictRequest(BaseModel):
    notam_ids: list[str] | None = None


class MonitorRequest(BaseModel):
    flight_id: str
    poll_interval_seconds: int = Field(default=30, ge=5, le=3600)


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    flight_id: str | None = None
    notam_id: str | None = None
    alert_type: str
    severity: str
    message: str
    is_read: bool
    created_at: datetime


class MapResponse(BaseModel):
    flight: dict[str, Any]
    route_coordinates: list[list[float]]
    waypoints: list[FlightWaypointOut]
    notam_overlays: list[dict[str, Any]]
