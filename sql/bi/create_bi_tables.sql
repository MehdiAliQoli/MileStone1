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
