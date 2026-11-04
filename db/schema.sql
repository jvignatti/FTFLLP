-- FTFLLP PostGIS schema v1.0 (2026-11-03)
CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE panoramas (
    pano_id         TEXT PRIMARY KEY,
    corridor        TEXT NOT NULL,
    split           TEXT NOT NULL,            -- DEV/VAL share a corridor; split applied at evaluation
    capture_date    TEXT,                     -- as returned by metadata (precision varies)
    road_bearing_deg DOUBLE PRECISION,
    geom            GEOMETRY(Point, 4326) NOT NULL,
    pulled_at       TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE images (
    image_id        BIGSERIAL PRIMARY KEY,
    pano_id         TEXT REFERENCES panoramas(pano_id),
    heading_deg     DOUBLE PRECISION NOT NULL,
    pitch_deg       DOUBLE PRECISION NOT NULL,
    fov_deg         DOUBLE PRECISION NOT NULL,
    width_px        INT NOT NULL,
    height_px       INT NOT NULL,
    file_sha256     TEXT NOT NULL,
    local_path      TEXT NOT NULL,            -- never committed
    UNIQUE (pano_id, heading_deg, pitch_deg, fov_deg, width_px, height_px)
);

CREATE TABLE detections (
    detection_id    BIGSERIAL PRIMARY KEY,
    iter_id         TEXT NOT NULL,
    image_id        BIGINT REFERENCES images(image_id),
    stage           TEXT NOT NULL CHECK (stage IN ('pole','luminaire')),
    parent_id       BIGINT REFERENCES detections(detection_id),  -- luminaire -> pole
    query           TEXT,
    score           DOUBLE PRECISION NOT NULL,
    bbox_px         DOUBLE PRECISION[4] NOT NULL,               -- x0,y0,x1,y1
    base_px         DOUBLE PRECISION[2]
);

CREATE TABLE observations (
    observation_id  BIGSERIAL PRIMARY KEY,
    iter_id         TEXT NOT NULL,
    pole_detection_id BIGINT REFERENCES detections(detection_id),
    method          TEXT NOT NULL,            -- ground_plane | triangulation | depth
    range_m         DOUBLE PRECISION,
    azimuth_deg     DOUBLE PRECISION,
    luminaire_score DOUBLE PRECISION,
    geom            GEOMETRY(Point, 4326) NOT NULL
);

CREATE TABLE assets (
    asset_id        BIGSERIAL PRIMARY KEY,
    iter_id         TEXT NOT NULL,
    has_luminaire   BOOLEAN NOT NULL,
    luminaire_count INT DEFAULT 1,
    luminaire_score DOUBLE PRECISION,
    pole_score      DOUBLE PRECISION,
    n_observations  INT NOT NULL,
    n_panos         INT NOT NULL,
    capture_date_min TEXT,
    capture_date_max TEXT,
    best_image_id   BIGINT REFERENCES images(image_id),
    geom            GEOMETRY(Point, 4326) NOT NULL,
    geom_sp         GEOMETRY(Point, 32145) GENERATED ALWAYS AS (ST_Transform(geom, 32145)) STORED,
    -- enrichment (never used for evaluation)
    lrs_route_id    TEXT,
    lrs_measure     DOUBLE PRECISION,
    side            TEXT,
    offset_m        DOUBLE PRECISION,
    tomtom_segment_id TEXT
);

CREATE TABLE asset_observations (
    asset_id        BIGINT REFERENCES assets(asset_id),
    observation_id  BIGINT REFERENCES observations(observation_id),
    PRIMARY KEY (asset_id, observation_id)
);

-- Evaluation results: IDs and distances only, never GT coordinates
CREATE TABLE eval_matches (
    iter_id         TEXT NOT NULL,
    split           TEXT NOT NULL,
    stage           TEXT NOT NULL,
    gt_id           TEXT,
    asset_id        BIGINT,
    distance_m      DOUBLE PRECISION,
    outcome         TEXT NOT NULL CHECK (outcome IN ('TP','FP','FN')),
    fn_cause        TEXT,
    fp_category     TEXT
);

-- GIS engineer audit loop (future training labels)
CREATE TABLE audit (
    audit_id        BIGSERIAL PRIMARY KEY,
    asset_id        BIGINT REFERENCES assets(asset_id),   -- NULL for missed assets
    status          TEXT NOT NULL CHECK (status IN ('confirmed','false_positive','missed','wrong_location','wrong_attribute')),
    corrected_has_luminaire BOOLEAN,
    corrected_geom  GEOMETRY(Point, 4326),
    reviewer        TEXT NOT NULL,
    reviewed_at     TIMESTAMPTZ DEFAULT now(),
    notes           TEXT
);

CREATE INDEX ON panoramas USING GIST (geom);
CREATE INDEX ON observations USING GIST (geom);
CREATE INDEX ON assets USING GIST (geom_sp);
CREATE INDEX ON assets (iter_id);
