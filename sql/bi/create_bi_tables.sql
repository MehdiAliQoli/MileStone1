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
