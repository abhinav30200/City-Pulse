-- ============================================================================
-- CityPulse Data Warehouse Schema
-- PostgreSQL initialization script
-- ============================================================================

-- Create the database (handled by Docker env var, but safe to include)
-- CREATE DATABASE citypulse_warehouse;

-- ─── Staging Table (Temporary Buffer) ────────────────────────────────────────
-- Spark writes cleaned data here first before moving to warehouse
CREATE TABLE IF NOT EXISTS traffic_raw_staging (
    id                  BIGSERIAL PRIMARY KEY,
    record_id           VARCHAR(20),
    vehicle_id          INTEGER,
    timestamp           TIMESTAMP,
    gps_lat             DOUBLE PRECISION,
    gps_lon             DOUBLE PRECISION,
    velocity            DOUBLE PRECISION DEFAULT 0.0,
    acceleration        DOUBLE PRECISION DEFAULT 0.0,
    lane_id             INTEGER DEFAULT -1,
    section_id          INTEGER DEFAULT -1,
    space_headway       DOUBLE PRECISION DEFAULT 0.0,
    time_headway        DOUBLE PRECISION DEFAULT 0.0,
    weather             VARCHAR(20),
    road_name           VARCHAR(50),
    city                VARCHAR(50),
    ingested_at         TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ─── Main Warehouse Table ────────────────────────────────────────────────────
-- Final clean + labeled traffic data
CREATE TABLE IF NOT EXISTS traffic_warehouse (
    id                  BIGSERIAL PRIMARY KEY,
    record_id           VARCHAR(20),
    vehicle_id          INTEGER,
    timestamp           VARCHAR(30),
    gps_lat             DOUBLE PRECISION,
    gps_lon             DOUBLE PRECISION,
    velocity            DOUBLE PRECISION DEFAULT 0.0,
    acceleration        DOUBLE PRECISION DEFAULT 0.0,
    lane_id             INTEGER DEFAULT -1,
    section_id          INTEGER DEFAULT -1,
    space_headway       DOUBLE PRECISION DEFAULT 0.0,
    time_headway        DOUBLE PRECISION DEFAULT 0.0,
    weather             VARCHAR(20),
    road_name           VARCHAR(50),
    city                VARCHAR(50),
    congestion_label    VARCHAR(10),   -- Low / Medium / High
    processed_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ─── Congestion Predictions Table ────────────────────────────────────────────
-- ML model prediction results
CREATE TABLE IF NOT EXISTS congestion_predictions (
    id                  BIGSERIAL PRIMARY KEY,
    record_id           VARCHAR(20),
    vehicle_id          INTEGER,
    road_name           VARCHAR(50),
    lane_id             INTEGER,
    section_id          INTEGER,
    city                VARCHAR(50),
    velocity            DOUBLE PRECISION,
    acceleration        DOUBLE PRECISION,
    space_headway       DOUBLE PRECISION,
    time_headway        DOUBLE PRECISION,
    predicted_label     VARCHAR(10),   -- Low / Medium / High
    confidence          DOUBLE PRECISION,
    predicted_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ─── Pipeline Metrics Table ──────────────────────────────────────────────────
-- Track throughput, latency, resource usage
CREATE TABLE IF NOT EXISTS pipeline_metrics (
    id                  BIGSERIAL PRIMARY KEY,
    metric_name         VARCHAR(50),
    metric_value        DOUBLE PRECISION,
    batch_id            INTEGER,
    records_processed   INTEGER,
    processing_time_ms  DOUBLE PRECISION,
    recorded_at         TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ─── Indexes for Performance ─────────────────────────────────────────────────
CREATE INDEX IF NOT EXISTS idx_warehouse_congestion ON traffic_warehouse(congestion_label);
CREATE INDEX IF NOT EXISTS idx_warehouse_road ON traffic_warehouse(road_name);
CREATE INDEX IF NOT EXISTS idx_warehouse_lane ON traffic_warehouse(lane_id);
CREATE INDEX IF NOT EXISTS idx_warehouse_city ON traffic_warehouse(city);
CREATE INDEX IF NOT EXISTS idx_warehouse_timestamp ON traffic_warehouse(timestamp);
CREATE INDEX IF NOT EXISTS idx_predictions_road ON congestion_predictions(road_name);
CREATE INDEX IF NOT EXISTS idx_predictions_label ON congestion_predictions(predicted_label);

-- ─── Views for Dashboard Queries ─────────────────────────────────────────────

-- Congestion distribution summary
CREATE OR REPLACE VIEW v_congestion_summary AS
SELECT
    congestion_label,
    COUNT(*) as record_count,
    ROUND(AVG(velocity)::numeric, 2) as avg_velocity,
    ROUND(AVG(acceleration)::numeric, 2) as avg_acceleration
FROM traffic_warehouse
GROUP BY congestion_label;

-- Average velocity by lane
CREATE OR REPLACE VIEW v_lane_metrics AS
SELECT
    lane_id,
    COUNT(*) as vehicle_count,
    ROUND(AVG(velocity)::numeric, 2) as avg_velocity,
    ROUND(AVG(acceleration)::numeric, 2) as avg_acceleration,
    ROUND(AVG(space_headway)::numeric, 2) as avg_space_headway
FROM traffic_warehouse
WHERE lane_id > 0
GROUP BY lane_id
ORDER BY lane_id;

-- Road-level congestion
CREATE OR REPLACE VIEW v_road_congestion AS
SELECT
    road_name,
    city,
    congestion_label,
    COUNT(*) as record_count,
    ROUND(AVG(velocity)::numeric, 2) as avg_velocity
FROM traffic_warehouse
GROUP BY road_name, city, congestion_label
ORDER BY road_name, congestion_label;
