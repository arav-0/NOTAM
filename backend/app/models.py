"""SQLAlchemy ORM models mirroring the 9-table NOTAM Intelligence schema."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Notam(Base):
    """Table 1: Core NOTAM record preserving raw text and structured attributes."""

    __tablename__ = "notams"

    id = Column(String(36), primary_key=True, default=_uuid)
    notam_number = Column(String(50), nullable=False, index=True)
    series = Column(String(10), nullable=True)
    notam_type = Column(String(10), nullable=False, default="N")  # N, R, C
    referenced_notam_number = Column(String(50), nullable=True)
    location_code = Column(String(10), nullable=False, index=True)
    fir_code = Column(String(10), nullable=True)
    q_code = Column(String(20), nullable=True)
    traffic = Column(String(10), nullable=True)
    purpose = Column(String(10), nullable=True)
    scope = Column(String(10), nullable=True)
    raw_text = Column(Text, nullable=False)
    description = Column(Text, nullable=True)
    decoded_text = Column(Text, nullable=True)
    restriction_type = Column(String(60), nullable=False, default="OTHER")
    affected_facility = Column(String(100), nullable=True)
    operational_state = Column(String(60), nullable=True)
    effective_start = Column(DateTime(timezone=True), nullable=True, index=True)
    effective_end = Column(DateTime(timezone=True), nullable=True, index=True)
    is_permanent = Column(Boolean, nullable=False, default=False)
    schedule = Column(Text, nullable=True)
    lower_altitude_ft = Column(Integer, nullable=True)
    upper_altitude_ft = Column(Integer, nullable=True)
    vertical_reference = Column(String(20), nullable=False, default="AMSL")
    source = Column(String(100), nullable=False, default="MANUAL_UPLOAD")
    status = Column(String(20), nullable=False, default="ACTIVE", index=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at = Column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    geometries = relationship(
        "NotamGeometry", back_populates="notam", cascade="all, delete-orphan"
    )
    embeddings = relationship(
        "NotamEmbedding", back_populates="notam", cascade="all, delete-orphan"
    )
    versions = relationship(
        "NotamVersion", back_populates="notam", cascade="all, delete-orphan"
    )


class NotamGeometry(Base):
    """Table 2: Spatial boundary associated with a NOTAM (WKT + circle metadata)."""

    __tablename__ = "notam_geometries"

    id = Column(String(36), primary_key=True, default=_uuid)
    notam_id = Column(String(36), ForeignKey("notams.id", ondelete="CASCADE"), nullable=False)
    geometry_wkt = Column(Text, nullable=True)
    center_lat = Column(Float, nullable=True)
    center_lon = Column(Float, nullable=True)
    radius_nm = Column(Float, nullable=True)
    geometry_source = Column(String(50), nullable=False, default="Q_LINE")

    notam = relationship("Notam", back_populates="geometries")


class Flight(Base):
    """Table 3: Flight plan, route geometry, altitude, and monitoring state."""

    __tablename__ = "flights"

    id = Column(String(36), primary_key=True, default=_uuid)
    flight_number = Column(String(30), nullable=False, index=True)
    departure_icao = Column(String(10), nullable=False)
    destination_icao = Column(String(10), nullable=False)
    alternate_icao = Column(String(10), nullable=True)
    departure_time = Column(DateTime(timezone=True), nullable=False)
    arrival_time = Column(DateTime(timezone=True), nullable=False)
    planned_cruise_altitude_ft = Column(Integer, nullable=False)
    route_string = Column(Text, nullable=False)
    route_geometry_wkt = Column(Text, nullable=True)
    is_monitored = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)

    waypoints = relationship(
        "FlightWaypoint",
        back_populates="flight",
        cascade="all, delete-orphan",
        order_by="FlightWaypoint.sequence_no",
    )
    impacts = relationship(
        "FlightNotamImpact", back_populates="flight", cascade="all, delete-orphan"
    )


class FlightWaypoint(Base):
    """Table 4: Ordered route waypoints with planned altitude and passage time."""

    __tablename__ = "flight_waypoints"

    id = Column(String(36), primary_key=True, default=_uuid)
    flight_id = Column(String(36), ForeignKey("flights.id", ondelete="CASCADE"), nullable=False)
    sequence_no = Column(Integer, nullable=False)
    waypoint_code = Column(String(20), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    altitude_ft = Column(Integer, nullable=False)
    estimated_time = Column(DateTime(timezone=True), nullable=False)

    flight = relationship("Flight", back_populates="waypoints")


class NotamRelationship(Base):
    """Table 5: Deduplication, replacement, cancellation, and conflict links."""

    __tablename__ = "notam_relationships"

    id = Column(String(36), primary_key=True, default=_uuid)
    notam_a_id = Column(String(36), ForeignKey("notams.id", ondelete="CASCADE"), nullable=False)
    notam_b_id = Column(String(36), ForeignKey("notams.id", ondelete="CASCADE"), nullable=False)
    relationship_type = Column(String(30), nullable=False)
    similarity_score = Column(Float, nullable=True)
    confidence = Column(Float, nullable=True)
    explanation = Column(Text, nullable=True)
    reviewed = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)


class NotamEmbedding(Base):
    """Table 6: Stored semantic vector embedding JSON per NOTAM."""

    __tablename__ = "notam_embeddings"

    id = Column(String(36), primary_key=True, default=_uuid)
    notam_id = Column(String(36), ForeignKey("notams.id", ondelete="CASCADE"), nullable=False)
    embedding_json = Column(Text, nullable=False)
    model_name = Column(String(100), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)

    notam = relationship("Notam", back_populates="embeddings")


class FlightNotamImpact(Base):
    """Table 7: Route intersection and operational relevance assessment."""

    __tablename__ = "flight_notam_impacts"

    id = Column(String(36), primary_key=True, default=_uuid)
    flight_id = Column(String(36), ForeignKey("flights.id", ondelete="CASCADE"), nullable=False)
    notam_id = Column(String(36), ForeignKey("notams.id", ondelete="CASCADE"), nullable=False)
    spatial_overlap = Column(Boolean, nullable=False, default=False)
    vertical_overlap = Column(Boolean, nullable=False, default=False)
    temporal_overlap = Column(Boolean, nullable=False, default=False)
    minimum_distance_nm = Column(Float, nullable=True)
    estimated_entry_time = Column(DateTime(timezone=True), nullable=True)
    estimated_exit_time = Column(DateTime(timezone=True), nullable=True)
    relevance_score = Column(Float, nullable=False, default=0.0)
    priority = Column(String(20), nullable=False, default="LOW")
    explanation = Column(Text, nullable=False)
    analysed_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)

    flight = relationship("Flight", back_populates="impacts")


class NotamVersion(Base):
    """Table 8: Version snapshots for NOTAM updates, replacements, and cancellations."""

    __tablename__ = "notam_versions"

    id = Column(String(36), primary_key=True, default=_uuid)
    notam_id = Column(String(36), ForeignKey("notams.id", ondelete="CASCADE"), nullable=False)
    version_number = Column(Integer, nullable=False)
    previous_version_id = Column(String(36), nullable=True)
    raw_text_snapshot = Column(Text, nullable=False)
    status = Column(String(20), nullable=False)
    recorded_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)

    notam = relationship("Notam", back_populates="versions")


class Alert(Base):
    """Table 9: Operational and continuous monitoring alerts."""

    __tablename__ = "alerts"

    id = Column(String(36), primary_key=True, default=_uuid)
    flight_id = Column(String(36), ForeignKey("flights.id", ondelete="CASCADE"), nullable=True)
    notam_id = Column(String(36), ForeignKey("notams.id", ondelete="CASCADE"), nullable=True)
    alert_type = Column(String(30), nullable=False)
    severity = Column(String(20), nullable=False)
    message = Column(Text, nullable=False)
    is_read = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
