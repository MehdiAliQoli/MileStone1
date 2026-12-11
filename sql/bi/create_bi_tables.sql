CREATE TABLE IF NOT EXISTS bi_sales_channel_monthly (
    year_month       TEXT NOT NULL,
    sales_month      DATE NOT NULL,
    sales_channel    TEXT NOT NULL,
    net_sales_usd    NUMERIC,
    gross_margin_usd NUMERIC,
    units_sold       BIGINT,
    transactions     BIGINT
);

CREATE TABLE IF NOT EXISTS bi_demand_monthly (
    year_month        TEXT NOT NULL,
    demand_month      DATE NOT NULL,
    hospital_id       TEXT,
    hospital_name     TEXT,
    medicine_id       TEXT,
    medicine_name     TEXT,
    therapeutic_class TEXT,
    forecast_packs    BIGINT,
    requested_packs   BIGINT,
    received_packs    BIGINT,
    unfulfilled_packs BIGINT
);

CREATE TABLE IF NOT EXISTS bi_medicine_velocity (
    medicine_id          TEXT NOT NULL,
    medicine_name        TEXT,
    therapeutic_class    TEXT,
    window_start         DATE,
    window_end           DATE,
    units_sold_3m        BIGINT,
    avg_monthly_packs    NUMERIC,
    mover_category       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bi_refresh_log (
    refresh_id    BIGSERIAL PRIMARY KEY,
    started_at    TIMESTAMPTZ NOT NULL,
    completed_at  TIMESTAMPTZ NOT NULL,
    sales_rows    INTEGER NOT NULL,
    demand_rows   INTEGER NOT NULL,
    velocity_rows INTEGER NOT NULL
);

-- ===== Phase 2 BI Tables =====
CREATE TABLE IF NOT EXISTS bi_inventory_warehouse_daily (
    snapshot_date            DATE NOT NULL,
    year_month               TEXT NOT NULL,
    warehouse_id             TEXT NOT NULL,
    warehouse_name           TEXT,
    region                   TEXT,
    therapeutic_class        TEXT,
    snapshot_lots            BIGINT,
    total_closing_packs      BIGINT,
    total_available_packs    BIGINT,
    total_bin_capacity_packs BIGINT,
    stockout_lots            BIGINT,
    stockout_risk_lots       BIGINT,
    overstock_lots           BIGINT,
    near_expiry_lots         BIGINT,
    at_risk_value_usd        NUMERIC,
    fefo_compliant_lots      BIGINT
);

CREATE TABLE IF NOT EXISTS bi_near_expiry_risk (
    snapshot_date      DATE NOT NULL,
    warehouse_id       TEXT NOT NULL,
    warehouse_name     TEXT,
    region             TEXT,
    medicine_id        TEXT NOT NULL,
    medicine_name      TEXT,
    therapeutic_class  TEXT,
    cold_chain_flag    INTEGER,
    storage_condition  TEXT,
    expiry_bucket      TEXT NOT NULL,
    lot_count          BIGINT,
    available_packs    BIGINT,
    closing_packs      BIGINT,
    at_risk_value_usd  NUMERIC,
    min_days_to_expiry BIGINT
);

CREATE TABLE IF NOT EXISTS bi_fefo_warehouse_zone (
    year_month               TEXT NOT NULL,
    snapshot_month           DATE NOT NULL,
    warehouse_id             TEXT NOT NULL,
    warehouse_name           TEXT,
    region                   TEXT,
    storage_zone_id          TEXT,
    storage_condition        TEXT,
    total_snapshots          BIGINT,
    fefo_compliant_lots      BIGINT,
    fefo_non_compliant_lots  BIGINT,
    expired_packs            BIGINT,
    damaged_packs            BIGINT,
    avg_dock_to_stock_hours  NUMERIC,
    avg_picking_accuracy_pct NUMERIC
);

ALTER TABLE bi_refresh_log ADD COLUMN IF NOT EXISTS inventory_daily_rows INTEGER DEFAULT 0;
ALTER TABLE bi_refresh_log ADD COLUMN IF NOT EXISTS near_expiry_rows INTEGER DEFAULT 0;
ALTER TABLE bi_refresh_log ADD COLUMN IF NOT EXISTS fefo_zone_rows INTEGER DEFAULT 0;

-- ===== Phase 3 BI Tables =====
CREATE TABLE IF NOT EXISTS bi_iot_thermal_excursion (
    event_date             DATE NOT NULL,
    year_month             TEXT NOT NULL,
    event_hour             INTEGER NOT NULL,
    asset_type             TEXT,
    device_id              TEXT,
    warehouse_id           TEXT,
    warehouse_name         TEXT,
    region                 TEXT,
    zone_or_vehicle        TEXT,
    storage_condition      TEXT,
    reading_count          BIGINT,
    min_temp_c             NUMERIC,
    max_temp_c             NUMERIC,
    avg_temp_c             NUMERIC,
    avg_humidity_pct       NUMERIC,
    max_shock_g            NUMERIC,
    temp_breach_count      BIGINT,
    humidity_breach_count  BIGINT,
    total_breach_count     BIGINT,
    door_open_events       BIGINT,
    excursion_degree_hours NUMERIC
);

CREATE TABLE IF NOT EXISTS bi_iot_breach_events (
    event_timestamp_utc   TIMESTAMPTZ,
    sensor_reading_id     TEXT NOT NULL,
    asset_type            TEXT,
    device_id             TEXT,
    warehouse_name        TEXT,
    region                TEXT,
    zone_or_vehicle       TEXT,
    shipment_id           TEXT,
    temperature_c         NUMERIC,
    storage_min_temp_c    NUMERIC,
    storage_max_temp_c    NUMERIC,
    temp_deviation_c      NUMERIC,
    relative_humidity_pct NUMERIC,
    shock_g               NUMERIC,
    door_open_flag        INTEGER,
    alert_severity        TEXT,
    latitude              NUMERIC,
    longitude             NUMERIC
);

CREATE TABLE IF NOT EXISTS bi_carrier_otif_freight (
    year_month          TEXT NOT NULL,
    dispatch_month      DATE NOT NULL,
    carrier_id          TEXT NOT NULL,
    carrier_name        TEXT,
    transport_mode      TEXT,
    warehouse_id        TEXT,
    warehouse_name      TEXT,
    region              TEXT,
    cold_chain_required INTEGER,
    shipment_lines      BIGINT,
    on_time_lines       BIGINT,
    in_full_lines       BIGINT,
    otif_lines          BIGINT,
    excursion_shipments BIGINT,
    shipped_packs       BIGINT,
    received_packs      BIGINT,
    damaged_packs       BIGINT,
    short_packs         BIGINT,
    freight_cost_usd    NUMERIC,
    avg_transit_hours   NUMERIC,
    avg_distance_miles  NUMERIC,
    avg_temp_c          NUMERIC,
    max_shock_g         NUMERIC
);

CREATE TABLE IF NOT EXISTS bi_batch_traceability_risk (
    production_batch_id     TEXT NOT NULL,
    manufacturing_order_id  TEXT,
    medicine_id             TEXT NOT NULL,
    medicine_name           TEXT,
    therapeutic_class       TEXT,
    cold_chain_flag         INTEGER,
    plant_name              TEXT,
    shipment_id             TEXT,
    carrier_name            TEXT,
    warehouse_id            TEXT,
    warehouse_name          TEXT,
    region                  TEXT,
    yield_pct               NUMERIC,
    otif_flag               INTEGER,
    transit_breaches        BIGINT,
    storage_breaches        BIGINT,
    max_recorded_temp_c     NUMERIC,
    min_recorded_temp_c     NUMERIC,
    current_available_packs BIGINT,
    at_risk_value_usd       NUMERIC,
    qa_disposition          TEXT
);

ALTER TABLE bi_refresh_log ADD COLUMN IF NOT EXISTS iot_thermal_rows INTEGER DEFAULT 0;
ALTER TABLE bi_refresh_log ADD COLUMN IF NOT EXISTS iot_breach_rows INTEGER DEFAULT 0;
ALTER TABLE bi_refresh_log ADD COLUMN IF NOT EXISTS carrier_otif_rows INTEGER DEFAULT 0;
ALTER TABLE bi_refresh_log ADD COLUMN IF NOT EXISTS batch_trace_rows INTEGER DEFAULT 0;
