-- NOTAM Intelligence - Full PostgreSQL + PostGIS + pgvector Schema
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Table 1: notams (Original notice + extracted information)
CREATE TABLE IF NOT EXISTS notams (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    notam_number VARCHAR(50) NOT NULL,
    series VARCHAR(10),
    notam_type VARCHAR(10) NOT NULL DEFAULT 'N', -- N, R, or C
    referenced_notam_number VARCHAR(50),
    location_code VARCHAR(10) NOT NULL,
    fir_code VARCHAR(10),
    q_code VARCHAR(20),
    traffic VARCHAR(10),
    purpose VARCHAR(10),
    scope VARCHAR(10),
    raw_text TEXT NOT NULL,
    description TEXT,
    decoded_text TEXT,
    restriction_type VARCHAR(60) NOT NULL DEFAULT 'OTHER',
    affected_facility VARCHAR(100),
    operational_state VARCHAR(60),
    effective_start TIMESTAMPTZ,
    effective_end TIMESTAMPTZ,
    is_permanent BOOLEAN DEFAULT FALSE,
    schedule TEXT,
    lower_altitude_ft INTEGER,
    upper_altitude_ft INTEGER,
    vertical_reference VARCHAR(20) DEFAULT 'AMSL',
    source VARCHAR(100) DEFAULT 'MANUAL_UPLOAD',
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE', -- ACTIVE, EXPIRED, CANCELLED, SUPERSEDED
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_notam_number_source UNIQUE (notam_number, source)
);

-- Table 2: notam_geometries (Spatial boundaries in WGS84)
CREATE TABLE IF NOT EXISTS notam_geometries (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    notam_id UUID NOT NULL REFERENCES notams(id) ON DELETE CASCADE,
    geometry GEOMETRY(Geometry, 4326),
    center_lat DOUBLE PRECISION,
    center_lon DOUBLE PRECISION,
    radius_nm DOUBLE PRECISION,
    geometry_source VARCHAR(50) DEFAULT 'Q_LINE'
);

-- Table 3: flights (Flight plan, route, altitude and timing)
CREATE TABLE IF NOT EXISTS flights (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    flight_number VARCHAR(30) NOT NULL,
    departure_icao VARCHAR(10) NOT NULL,
    destination_icao VARCHAR(10) NOT NULL,
    alternate_icao VARCHAR(10),
    departure_time TIMESTAMPTZ NOT NULL,
    arrival_time TIMESTAMPTZ NOT NULL,
    planned_cruise_altitude_ft INTEGER NOT NULL,
    route_string TEXT NOT NULL,
    route_geometry GEOMETRY(LineString, 4326),
    is_monitored BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Table 4: flight_waypoints (Route geometry and altitude/time profile)
CREATE TABLE IF NOT EXISTS flight_waypoints (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    flight_id UUID NOT NULL REFERENCES flights(id) ON DELETE CASCADE,
    sequence_no INTEGER NOT NULL,
    waypoint_code VARCHAR(20) NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    altitude_ft INTEGER NOT NULL,
    estimated_time TIMESTAMPTZ NOT NULL
);

-- Table 5: notam_relationships (Duplicates, replacements, cancellations, conflicts)
CREATE TABLE IF NOT EXISTS notam_relationships (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    notam_a_id UUID NOT NULL REFERENCES notams(id) ON DELETE CASCADE,
    notam_b_id UUID NOT NULL REFERENCES notams(id) ON DELETE CASCADE,
    relationship_type VARCHAR(30) NOT NULL, -- EXACT_DUPLICATE, SEMANTIC_DUPLICATE, RELATED, REPLACEMENT, CANCELLATION, CONFLICT
    similarity_score DOUBLE PRECISION,
    confidence DOUBLE PRECISION,
    explanation TEXT,
    reviewed BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Table 6: notam_embeddings (Semantic representations)
CREATE TABLE IF NOT EXISTS notam_embeddings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    notam_id UUID NOT NULL REFERENCES notams(id) ON DELETE CASCADE,
    embedding VECTOR(384),
    model_name VARCHAR(100) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Table 7: flight_notam_impacts (Relevance and intersection results)
CREATE TABLE IF NOT EXISTS flight_notam_impacts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    flight_id UUID NOT NULL REFERENCES flights(id) ON DELETE CASCADE,
    notam_id UUID NOT NULL REFERENCES notams(id) ON DELETE CASCADE,
    spatial_overlap BOOLEAN NOT NULL DEFAULT FALSE,
    vertical_overlap BOOLEAN NOT NULL DEFAULT FALSE,
    temporal_overlap BOOLEAN NOT NULL DEFAULT FALSE,
    minimum_distance_nm DOUBLE PRECISION,
    estimated_entry_time TIMESTAMPTZ,
    estimated_exit_time TIMESTAMPTZ,
    relevance_score DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    priority VARCHAR(20) NOT NULL DEFAULT 'LOW', -- CRITICAL, HIGH, MODERATE, LOW
    explanation TEXT NOT NULL,
    analysed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Table 8: notam_versions (Change history)
CREATE TABLE IF NOT EXISTS notam_versions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    notam_id UUID NOT NULL REFERENCES notams(id) ON DELETE CASCADE,
    version_number INTEGER NOT NULL,
    previous_version_id UUID REFERENCES notam_versions(id),
    raw_text_snapshot TEXT NOT NULL,
    status VARCHAR(20) NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Table 9: alerts (New restrictions, changed impact and warnings)
CREATE TABLE IF NOT EXISTS alerts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    flight_id UUID REFERENCES flights(id) ON DELETE CASCADE,
    notam_id UUID REFERENCES notams(id) ON DELETE CASCADE,
    alert_type VARCHAR(30) NOT NULL, -- NEW, UPDATED, CANCELLED, CONFLICT, MONITORING
    severity VARCHAR(20) NOT NULL, -- CRITICAL, HIGH, MODERATE, LOW
    message TEXT NOT NULL,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_notam_location ON notams(location_code);
CREATE INDEX IF NOT EXISTS idx_notam_status ON notams(status);
CREATE INDEX IF NOT EXISTS idx_notam_validity ON notams(effective_start, effective_end);
CREATE INDEX IF NOT EXISTS idx_notam_geometry ON notam_geometries USING GIST(geometry);
CREATE INDEX IF NOT EXISTS idx_flight_geometry ON flights USING GIST(route_geometry);
CREATE INDEX IF NOT EXISTS idx_impacts_flight ON flight_notam_impacts(flight_id);
CREATE INDEX IF NOT EXISTS idx_alerts_flight ON alerts(flight_id, is_read);
