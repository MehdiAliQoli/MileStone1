CREATE TABLE IF NOT EXISTS bi_enterprise_inventory (
    month DATE NOT NULL,
    medicine_id TEXT NOT NULL,
    medicine_name TEXT NOT NULL,
    released_packs BIGINT NOT NULL,
    inbound_packs BIGINT NOT NULL,
    sold_packs BIGINT NOT NULL,
    requested_packs BIGINT NOT NULL,
    unfulfilled_packs BIGINT NOT NULL,
    available_packs BIGINT,
    stockout_risk_lots BIGINT,
    overstock_lots BIGINT,
    near_expiry_packs BIGINT,
    near_expiry_value_usd NUMERIC,
    tracked_readings BIGINT NOT NULL,
    breach_readings BIGINT NOT NULL,
    therapeutic_class TEXT NOT NULL DEFAULT 'Unclassified',
    storage_requirement TEXT NOT NULL DEFAULT 'Unknown',
    PRIMARY KEY (month, medicine_id)
);

ALTER TABLE bi_enterprise_inventory
    ADD COLUMN IF NOT EXISTS therapeutic_class TEXT NOT NULL DEFAULT 'Unclassified',
    ADD COLUMN IF NOT EXISTS storage_requirement TEXT NOT NULL DEFAULT 'Unknown';

CREATE TABLE IF NOT EXISTS enterprise_refresh_log (
    run_id TEXT PRIMARY KEY,
    published_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    inventory_rows BIGINT NOT NULL
);

CREATE TABLE IF NOT EXISTS enterprise_task_attempt (
    run_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    attempt INTEGER NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL,
    sla_seconds INTEGER NOT NULL,
    error_message TEXT,
    PRIMARY KEY (run_id, task_id, attempt)
);

CREATE INDEX IF NOT EXISTS enterprise_task_finished_idx
    ON enterprise_task_attempt (finished_at);
