-- ===== Fact 1: transaction fact. Grain = 1 sales transaction =====
CREATE TABLE IF NOT EXISTS fact_pharmacy_sales (
    sales_transaction_id     VARCHAR PRIMARY KEY,     -- degenerate key
    sales_date_key           INTEGER NOT NULL,        -- -> dim_date (role: sales date)
    medicine_key             INTEGER NOT NULL,        -- -> dim_medicine (as of sale date)
    pharmacy_key             INTEGER NOT NULL,
    warehouse_lot_key        INTEGER NOT NULL,
    sales_junk_key           INTEGER NOT NULL,
    production_batch_id      VARCHAR,                 -- degenerate (no DimBatch in Phase 1)
    quantity_sold_packs      BIGINT,
    gross_sales_amount_usd   DECIMAL(18,4),
    discount_amount_usd      DECIMAL(18,4),
    net_sales_amount_usd     DECIMAL(18,4),
    cost_of_goods_sold_usd   DECIMAL(18,4),
    gross_margin_usd         DECIMAL(18,4),
    sales_tax_usd            DECIMAL(18,4),
    returned_quantity_packs  BIGINT,
    days_to_expiry_at_sale   BIGINT,
    delivery_otif_flag       TINYINT,
    return_flag              TINYINT,
    src_row_id               BIGINT,                  -- staging _row_id (lineage)
    loaded_at                TIMESTAMP DEFAULT current_timestamp
);

-- ===== Fact 2: periodic snapshot. Grain = hospital x medicine x month =====
CREATE TABLE IF NOT EXISTS fact_hospital_demand (
    hospital_demand_record_id        VARCHAR PRIMARY KEY,
    demand_month_key                 INTEGER NOT NULL,   -- -> dim_date (role: demand month, 1st of month)
    hospital_key                     INTEGER NOT NULL,
    medicine_key                     INTEGER NOT NULL,
    forecast_demand_packs            BIGINT,
    requested_quantity_packs         BIGINT,
    approved_quantity_packs          BIGINT,
    received_quantity_packs          BIGINT,
    emergency_request_quantity_packs BIGINT,
    dispensed_quantity_packs         BIGINT,
    consumed_quantity_packs          BIGINT,
    wastage_quantity_packs           BIGINT,
    opening_stock_packs              BIGINT,
    closing_stock_packs              BIGINT,
    unfulfilled_demand_packs         BIGINT,
    stockout_days                    BIGINT,
    service_level_pct                DECIMAL(18,4),
    estimated_disease_cases          BIGINT,
    demand_trend_index               DECIMAL(18,4),
    average_lead_time_days           DECIMAL(18,4),
    src_row_id                       BIGINT,
    loaded_at                        TIMESTAMP DEFAULT current_timestamp
);

-- ===== Role-playing views over dim_date =====
CREATE OR REPLACE VIEW dim_sales_date     AS SELECT * FROM dim_date;
CREATE OR REPLACE VIEW dim_demand_month   AS SELECT * FROM dim_date;
CREATE OR REPLACE VIEW dim_order_date     AS SELECT * FROM dim_date;
CREATE OR REPLACE VIEW dim_dispatch_date  AS SELECT * FROM dim_date;
CREATE OR REPLACE VIEW dim_snapshot_date  AS SELECT * FROM dim_date;
CREATE OR REPLACE VIEW dim_expiry_date    AS SELECT * FROM dim_date;

-- ===== Phase 2 Fact 3: manufacturing batch fact. Grain = 1 manufacturing order =====
CREATE TABLE IF NOT EXISTS fact_manufacturing (
    manufacturing_order_id       VARCHAR PRIMARY KEY,
    order_date_key               INTEGER NOT NULL,
    release_date_key             INTEGER NOT NULL,
    expiry_date_key              INTEGER NOT NULL,
    medicine_key                 INTEGER NOT NULL,
    plant_key                    INTEGER NOT NULL,
    production_batch_key         INTEGER NOT NULL,
    planned_quantity_packs       BIGINT,
    actual_quantity_packs        BIGINT,
    rejected_quantity_packs      BIGINT,
    released_quantity_packs      BIGINT,
    yield_pct                    DECIMAL(18,4),
    manufacturing_lead_time_days BIGINT,
    setup_hours                  DECIMAL(18,4),
    run_hours                    DECIMAL(18,4),
    downtime_hours               DECIMAL(18,4),
    delay_days                   BIGINT,
    labor_cost_usd               DECIMAL(18,4),
    material_cost_usd            DECIMAL(18,4),
    overhead_cost_usd            DECIMAL(18,4),
    total_manufacturing_cost_usd DECIMAL(18,4),
    cost_per_released_pack_usd   DECIMAL(18,4),
    deviation_flag               TINYINT,
    src_row_id                   BIGINT,
    loaded_at                    TIMESTAMP DEFAULT current_timestamp
);

-- ===== Phase 2 Fact 4: inbound delivery line fact. Grain = 1 shipment line =====
CREATE TABLE IF NOT EXISTS fact_manufacturer_delivery (
    delivery_line_id             VARCHAR PRIMARY KEY,
    shipment_id                  VARCHAR NOT NULL,
    shipment_line_number         INTEGER NOT NULL,
    dispatch_date_key            INTEGER NOT NULL,
    promised_date_key            INTEGER NOT NULL,
    actual_delivery_date_key     INTEGER NOT NULL,
    medicine_key                 INTEGER NOT NULL,
    plant_key                    INTEGER NOT NULL,
    warehouse_key                INTEGER NOT NULL,
    carrier_key                  INTEGER NOT NULL,
    production_batch_key         INTEGER NOT NULL,
    manufacturing_order_id       VARCHAR,
    shipped_quantity_packs       BIGINT,
    received_quantity_packs      BIGINT,
    damaged_quantity_packs       BIGINT,
    short_quantity_packs         BIGINT,
    distance_miles               DECIMAL(18,4),
    transit_hours                DECIMAL(18,4),
    freight_cost_usd             DECIMAL(18,4),
    freight_cost_per_pack_usd    DECIMAL(18,4),
    cold_chain_required_flag     TINYINT,
    on_time_delivery_flag        TINYINT,
    in_full_delivery_flag        TINYINT,
    otif_flag                    TINYINT,
    temperature_excursion_flag   TINYINT,
    src_row_id                   BIGINT,
    loaded_at                    TIMESTAMP DEFAULT current_timestamp
);

-- ===== Phase 2 Fact 5: periodic daily inventory snapshot. Grain = Warehouse x Lot x Day =====
CREATE TABLE IF NOT EXISTS fact_inventory_snapshot (
    inventory_snapshot_id        VARCHAR PRIMARY KEY,
    snapshot_date_key            INTEGER NOT NULL,
    expiry_date_key              INTEGER NOT NULL,
    medicine_key                 INTEGER NOT NULL,
    warehouse_key                INTEGER NOT NULL,
    warehouse_lot_key            INTEGER NOT NULL,
    inventory_junk_key           INTEGER NOT NULL,
    production_batch_key         INTEGER NOT NULL,
    inbound_shipment_id          VARCHAR,
    days_to_expiry               BIGINT,
    opening_quantity_packs       BIGINT,
    received_quantity_packs      BIGINT,
    putaway_quantity_packs       BIGINT,
    quarantine_quantity_packs    BIGINT,
    available_quantity_packs     BIGINT,
    reserved_quantity_packs      BIGINT,
    picked_quantity_packs        BIGINT,
    shipped_quantity_packs       BIGINT,
    transfer_in_quantity_packs   BIGINT,
    transfer_out_quantity_packs  BIGINT,
    damaged_quantity_packs       BIGINT,
    expired_quantity_packs       BIGINT,
    adjustment_quantity_packs    BIGINT,
    closing_quantity_packs       BIGINT,
    allocated_bin_capacity_packs BIGINT,
    stockout_flag                TINYINT,
    near_expiry_flag             TINYINT,
    fefo_compliance_flag         TINYINT,
    cycle_count_performed_flag   TINYINT,
    cycle_count_variance_packs   BIGINT,
    dock_to_stock_hours          DECIMAL(18,4),
    order_picking_accuracy_pct   DECIMAL(18,4),
    stockout_risk_flag           TINYINT,
    overstock_flag               TINYINT,
    at_risk_value_usd            DECIMAL(18,4),
    src_row_id                   BIGINT,
    loaded_at                    TIMESTAMP DEFAULT current_timestamp
);