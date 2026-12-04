from src.transform.scd import load_dim_medicine


def _count(con, t):
    return con.execute(f"SELECT count(*) FROM {t}").fetchall()[0][0]


def _has_rows(con, tmp):
    return con.execute(f"SELECT count(*) FROM {tmp}").fetchall()[0][0] > 0


def load_dim_pharmacy(con):
    before = _count(con, "dim_pharmacy")
    con.execute("""
        CREATE OR REPLACE TEMP TABLE src_pharmacy AS
        SELECT pharmacyid AS pharmacy_id, pharmacygln AS pharmacy_gln, pharmacyname AS pharmacy_name,
               pharmacytype AS pharmacy_type, pharmacycity AS pharmacy_city,
               pharmacystate AS pharmacy_state, countrycode AS country_code, hospitalid AS hospital_id
        FROM new_sales WHERE pharmacyid IS NOT NULL
        QUALIFY row_number() OVER (PARTITION BY pharmacyid ORDER BY _row_id DESC) = 1
    """)
    con.execute("""
        UPDATE dim_pharmacy d SET pharmacy_gln = s.pharmacy_gln, pharmacy_name = s.pharmacy_name,
            pharmacy_type = s.pharmacy_type, pharmacy_city = s.pharmacy_city,
            pharmacy_state = s.pharmacy_state, country_code = s.country_code, hospital_id = s.hospital_id
        FROM src_pharmacy s WHERE d.pharmacy_id = s.pharmacy_id
    """)
    con.execute("""
        INSERT INTO dim_pharmacy (pharmacy_id, pharmacy_gln, pharmacy_name, pharmacy_type,
                                  pharmacy_city, pharmacy_state, country_code, hospital_id)
        SELECT s.pharmacy_id, s.pharmacy_gln, s.pharmacy_name, s.pharmacy_type, s.pharmacy_city,
               s.pharmacy_state, s.country_code, s.hospital_id
        FROM src_pharmacy s
        WHERE NOT EXISTS (SELECT 1 FROM dim_pharmacy d WHERE d.pharmacy_id = s.pharmacy_id)
    """)
    return _count(con, "dim_pharmacy") - before


def load_dim_hospital(con):
    before = _count(con, "dim_hospital")
    con.execute("""
        CREATE OR REPLACE TEMP TABLE src_hospital AS
        SELECT hospitalid AS hospital_id, hospitalgln AS hospital_gln, hospitalname AS hospital_name,
               hospitaltype AS hospital_type, hospitalpharmacyid AS hospital_pharmacy_id,
               city, state, countrycode AS country_code,
               m_int(licensedbeds) AS licensed_beds, m_int(icubeds) AS icu_beds,
               tramalevel_placeholder AS trauma_level,
               m_int(catchmentpopulation) AS catchment_population,
               m_num(averageoccupancyratepct) AS average_occupancy_rate_pct
        FROM new_demand WHERE hospitalid IS NOT NULL
        QUALIFY row_number() OVER (PARTITION BY hospitalid ORDER BY _row_id DESC) = 1
    """.replace("tramalevel_placeholder", "traumalevel"))
    con.execute("""
        UPDATE dim_hospital d SET hospital_gln = s.hospital_gln, hospital_name = s.hospital_name,
            hospital_type = s.hospital_type, hospital_pharmacy_id = s.hospital_pharmacy_id,
            city = s.city, state = s.state, country_code = s.country_code,
            licensed_beds = s.licensed_beds, icu_beds = s.icu_beds, trauma_level = s.trauma_level,
            catchment_population = s.catchment_population,
            average_occupancy_rate_pct = s.average_occupancy_rate_pct
        FROM src_hospital s WHERE d.hospital_id = s.hospital_id
    """)
    con.execute("""
        INSERT INTO dim_hospital (hospital_id, hospital_gln, hospital_name, hospital_type,
            hospital_pharmacy_id, city, state, country_code, licensed_beds, icu_beds,
            trauma_level, catchment_population, average_occupancy_rate_pct)
        SELECT s.hospital_id, s.hospital_gln, s.hospital_name, s.hospital_type,
               s.hospital_pharmacy_id, s.city, s.state, s.country_code, s.licensed_beds,
               s.icu_beds, s.trauma_level, s.catchment_population, s.average_occupancy_rate_pct
        FROM src_hospital s
        WHERE NOT EXISTS (SELECT 1 FROM dim_hospital d WHERE d.hospital_id = s.hospital_id)
    """)
    return _count(con, "dim_hospital") - before


def load_dim_warehouse_lot(con):
    before = _count(con, "dim_warehouse_lot")
    # real lots from file 04 (latest snapshot per lot)
    con.execute("""
        CREATE OR REPLACE TEMP TABLE src_lot AS
        SELECT warehouselotid AS warehouse_lot_id, warehouseid AS warehouse_id,
               warehousename AS warehouse_name, storagezoneid AS storage_zone_id,
               storagecondition AS storage_condition, productionbatchid AS production_batch_id,
               m_date(batchexpirydate) AS batch_expiry_date,
               m_flag(nearexpiryflag) AS near_expiry_flag,
               m_flag(fefocomplianceflag) AS fefo_compliance_flag
        FROM new_warehouse WHERE warehouselotid IS NOT NULL
        QUALIFY row_number() OVER (PARTITION BY warehouselotid ORDER BY _row_id DESC) = 1
    """)
    con.execute("""
        UPDATE dim_warehouse_lot d SET warehouse_id = s.warehouse_id, warehouse_name = s.warehouse_name,
            storage_zone_id = s.storage_zone_id, storage_condition = s.storage_condition,
            production_batch_id = s.production_batch_id, batch_expiry_date = s.batch_expiry_date,
            near_expiry_flag = s.near_expiry_flag, fefo_compliance_flag = s.fefo_compliance_flag,
            is_inferred = false
        FROM src_lot s WHERE d.warehouse_lot_id = s.warehouse_lot_id
    """)
    con.execute("""
        INSERT INTO dim_warehouse_lot (warehouse_lot_id, warehouse_id, warehouse_name, storage_zone_id,
            storage_condition, production_batch_id, batch_expiry_date, near_expiry_flag,
            fefo_compliance_flag, is_inferred)
        SELECT s.warehouse_lot_id, s.warehouse_id, s.warehouse_name, s.storage_zone_id,
               s.storage_condition, s.production_batch_id, s.batch_expiry_date,
               s.near_expiry_flag, s.fefo_compliance_flag, false
        FROM src_lot s
        WHERE NOT EXISTS (SELECT 1 FROM dim_warehouse_lot d WHERE d.warehouse_lot_id = s.warehouse_lot_id)
    """)
    # inferred members: lots referenced by sales but missing from dim
    con.execute("""
        INSERT INTO dim_warehouse_lot (warehouse_lot_id, production_batch_id, is_inferred)
        SELECT warehouselotid, any_value(productionbatchid), true
        FROM new_sales
        WHERE warehouselotid IS NOT NULL
          AND NOT EXISTS (SELECT 1 FROM dim_warehouse_lot d WHERE d.warehouse_lot_id = new_sales.warehouselotid)
        GROUP BY warehouselotid
    """)
    return _count(con, "dim_warehouse_lot") - before


def load_dim_sales_junk(con):
    before = _count(con, "dim_sales_junk")
    con.execute("""
        INSERT INTO dim_sales_junk (sales_channel, payment_method, payer_type, customer_segment, promotion_code)
        SELECT c.* FROM (
            SELECT DISTINCT COALESCE(saleschannel, 'Unknown'), COALESCE(paymentmethod, 'Unknown'),
                   COALESCE(payertype, 'Unknown'), COALESCE(customersegment, 'Unknown'),
                   COALESCE(promotioncode, 'Unknown')
            FROM new_sales) AS c(ch, pm, pt, cs, pc)
        WHERE NOT EXISTS (SELECT 1 FROM dim_sales_junk j
                          WHERE j.sales_channel = c.ch AND j.payment_method = c.pm
                            AND j.payer_type = c.pt AND j.customer_segment = c.cs
                            AND j.promotion_code = c.pc)
    """)
    return _count(con, "dim_sales_junk") - before


# (step name, function). Dimensions always load before facts.
def load_dim_plant(con):
    before = _count(con, "dim_plant")
    has_del = _has_rows(con, "new_delivery")
    has_mfg = _has_rows(con, "new_manufacturing")
    if not has_del and not has_mfg:
        return 0
    if has_del:
        con.execute("""
            CREATE OR REPLACE TEMP TABLE src_plant AS
            SELECT originplantid AS plant_id, originplantgln AS plant_gln, originplantname AS plant_name
            FROM new_delivery WHERE originplantid IS NOT NULL
            QUALIFY row_number() OVER (PARTITION BY originplantid ORDER BY _row_id DESC) = 1
        """)
        con.execute("""
            UPDATE dim_plant d SET plant_gln = s.plant_gln, plant_name = s.plant_name
            FROM src_plant s WHERE d.plant_id = s.plant_id
        """)
        con.execute("""
            INSERT INTO dim_plant (plant_id, plant_gln, plant_name)
            SELECT s.plant_id, s.plant_gln, s.plant_name FROM src_plant s
            WHERE NOT EXISTS (SELECT 1 FROM dim_plant d WHERE d.plant_id = s.plant_id)
        """)
    if has_mfg:
        con.execute("""
            INSERT INTO dim_plant (plant_id, plant_name)
            SELECT DISTINCT plantid, plantid
            FROM new_manufacturing
            WHERE plantid IS NOT NULL
              AND NOT EXISTS (SELECT 1 FROM dim_plant d WHERE d.plant_id = new_manufacturing.plantid)
        """)
    return _count(con, "dim_plant") - before


def load_dim_warehouse(con):
    before = _count(con, "dim_warehouse")
    has_wh = _has_rows(con, "new_warehouse")
    has_del = _has_rows(con, "new_delivery")
    if not has_wh and not has_del:
        return 0
    region_expr = """
        CASE warehouse_id
            WHEN 'WH001' THEN 'Northeast'
            WHEN 'WH002' THEN 'Midwest'
            WHEN 'WH003' THEN 'South'
            WHEN 'WH004' THEN 'West'
            WHEN 'WH005' THEN 'Southeast'
            WHEN 'WH006' THEN 'New England'
            ELSE COALESCE(state, 'Other')
        END
    """
    if has_del:
        con.execute(f"""
            CREATE OR REPLACE TEMP TABLE src_wh_del AS
            SELECT destinationwarehouseid AS warehouse_id,
                   destinationwarehousegln AS warehouse_gln,
                   destinationwarehousename AS warehouse_name,
                   destinationcity AS city,
                   destinationstate AS state,
                   destinationcountrycode AS country_code
            FROM new_delivery WHERE destinationwarehouseid IS NOT NULL
            QUALIFY row_number() OVER (PARTITION BY destinationwarehouseid ORDER BY _row_id DESC) = 1
        """)
        con.execute(f"""
            UPDATE dim_warehouse d SET
                warehouse_gln = COALESCE(s.warehouse_gln, d.warehouse_gln),
                warehouse_name = COALESCE(s.warehouse_name, d.warehouse_name),
                city = COALESCE(s.city, d.city),
                state = COALESCE(s.state, d.state),
                country_code = COALESCE(s.country_code, d.country_code),
                region = {region_expr.replace('warehouse_id', 's.warehouse_id').replace('state', 's.state')}
            FROM src_wh_del s WHERE d.warehouse_id = s.warehouse_id
        """)
        con.execute(f"""
            INSERT INTO dim_warehouse (warehouse_id, warehouse_gln, warehouse_name, region, city, state, country_code)
            SELECT s.warehouse_id, s.warehouse_gln, s.warehouse_name,
                   {region_expr.replace('warehouse_id', 's.warehouse_id').replace('state', 's.state')},
                   s.city, s.state, s.country_code
            FROM src_wh_del s
            WHERE NOT EXISTS (SELECT 1 FROM dim_warehouse d WHERE d.warehouse_id = s.warehouse_id)
        """)
    if has_wh:
        con.execute("""
            CREATE OR REPLACE TEMP TABLE src_wh_snap AS
            SELECT warehouseid AS warehouse_id,
                   warehousegln AS warehouse_gln,
                   warehousename AS warehouse_name,
                   m_int(warehousetotalcapacitypacks) AS warehouse_total_capacity_packs
            FROM new_warehouse WHERE warehouseid IS NOT NULL
            QUALIFY row_number() OVER (PARTITION BY warehouseid ORDER BY _row_id DESC) = 1
        """)
        con.execute("""
            UPDATE dim_warehouse d SET
                warehouse_gln = COALESCE(s.warehouse_gln, d.warehouse_gln),
                warehouse_name = COALESCE(s.warehouse_name, d.warehouse_name),
                warehouse_total_capacity_packs = COALESCE(s.warehouse_total_capacity_packs, d.warehouse_total_capacity_packs)
            FROM src_wh_snap s WHERE d.warehouse_id = s.warehouse_id
        """)
        con.execute("""
            INSERT INTO dim_warehouse (warehouse_id, warehouse_gln, warehouse_name, region, warehouse_total_capacity_packs)
            SELECT s.warehouse_id, s.warehouse_gln, s.warehouse_name,
                   CASE s.warehouse_id
                       WHEN 'WH001' THEN 'Northeast'
                       WHEN 'WH002' THEN 'Midwest'
                       WHEN 'WH003' THEN 'South'
                       WHEN 'WH004' THEN 'West'
                       WHEN 'WH005' THEN 'Southeast'
                       WHEN 'WH006' THEN 'New England'
                       ELSE 'Other'
                   END,
                   s.warehouse_total_capacity_packs
            FROM src_wh_snap s
            WHERE NOT EXISTS (SELECT 1 FROM dim_warehouse d WHERE d.warehouse_id = s.warehouse_id)
        """)
    return _count(con, "dim_warehouse") - before


def load_dim_carrier(con):
    if not _has_rows(con, "new_delivery"):
        return 0
    before = _count(con, "dim_carrier")
    con.execute("""
        CREATE OR REPLACE TEMP TABLE src_carrier AS
        SELECT carrierid AS carrier_id, carriername AS carrier_name, transportmode AS transport_mode
        FROM new_delivery WHERE carrierid IS NOT NULL
        QUALIFY row_number() OVER (PARTITION BY carrierid ORDER BY _row_id DESC) = 1
    """)
    con.execute("""
        UPDATE dim_carrier d SET carrier_name = s.carrier_name, transport_mode = s.transport_mode
        FROM src_carrier s WHERE d.carrier_id = s.carrier_id
    """)
    con.execute("""
        INSERT INTO dim_carrier (carrier_id, carrier_name, transport_mode)
        SELECT s.carrier_id, s.carrier_name, s.transport_mode FROM src_carrier s
        WHERE NOT EXISTS (SELECT 1 FROM dim_carrier d WHERE d.carrier_id = s.carrier_id)
    """)
    return _count(con, "dim_carrier") - before


def load_dim_production_batch(con):
    before = _count(con, "dim_production_batch")
    if _has_rows(con, "new_manufacturing"):
        con.execute("""
            CREATE OR REPLACE TEMP TABLE src_batch AS
            SELECT productionbatchid AS production_batch_id,
                   manufacturingorderid AS manufacturing_order_id,
                   demandsignalsource AS demand_signal_source,
                   planningruntype AS planning_run_type,
                   manufacturingpriority AS manufacturing_priority,
                   batchstatus AS batch_status,
                   qualityteststatus AS quality_test_status,
                   delayreason AS delay_reason,
                   m_flag(deviationflag) AS deviation_flag,
                   deviationcategory AS deviation_category,
                   m_date(batchreleasedate) AS batch_release_date,
                   m_date(expirydate) AS expiry_date
            FROM new_manufacturing WHERE productionbatchid IS NOT NULL
            QUALIFY row_number() OVER (PARTITION BY productionbatchid ORDER BY _row_id DESC) = 1
        """)
        con.execute("""
            UPDATE dim_production_batch d SET
                manufacturing_order_id = s.manufacturing_order_id,
                demand_signal_source = s.demand_signal_source,
                planning_run_type = s.planning_run_type,
                manufacturing_priority = s.manufacturing_priority,
                batch_status = s.batch_status,
                quality_test_status = s.quality_test_status,
                delay_reason = s.delay_reason,
                deviation_flag = s.deviation_flag,
                deviation_category = s.deviation_category,
                batch_release_date = s.batch_release_date,
                expiry_date = s.expiry_date,
                is_inferred = false
            FROM src_batch s WHERE d.production_batch_id = s.production_batch_id
        """)
        con.execute("""
            INSERT INTO dim_production_batch (
                production_batch_id, manufacturing_order_id, demand_signal_source, planning_run_type,
                manufacturing_priority, batch_status, quality_test_status, delay_reason,
                deviation_flag, deviation_category, batch_release_date, expiry_date, is_inferred)
            SELECT s.production_batch_id, s.manufacturing_order_id, s.demand_signal_source, s.planning_run_type,
                   s.manufacturing_priority, s.batch_status, s.quality_test_status, s.delay_reason,
                   s.deviation_flag, s.deviation_category, s.batch_release_date, s.expiry_date, false
            FROM src_batch s
            WHERE NOT EXISTS (SELECT 1 FROM dim_production_batch d WHERE d.production_batch_id = s.production_batch_id)
        """)
    for tmp in ("new_delivery", "new_warehouse"):
        if _has_rows(con, tmp):
            con.execute(f"""
                INSERT INTO dim_production_batch (production_batch_id, is_inferred)
                SELECT DISTINCT productionbatchid, true
                FROM {tmp}
                WHERE productionbatchid IS NOT NULL
                  AND NOT EXISTS (SELECT 1 FROM dim_production_batch d WHERE d.production_batch_id = {tmp}.productionbatchid)
            """)
    return _count(con, "dim_production_batch") - before


def load_dim_inventory_junk(con):
    if not _has_rows(con, "new_warehouse"):
        return 0
    before = _count(con, "dim_inventory_junk")
    con.execute("""
        INSERT INTO dim_inventory_junk (storage_zone_id, storage_condition, inventory_status, warehouse_activity_status)
        SELECT c.* FROM (
            SELECT DISTINCT COALESCE(storagezoneid, 'Unknown'),
                   COALESCE(storagecondition, 'Unknown'),
                   COALESCE(inventorystatus, 'Unknown'),
                   COALESCE(warehouseactivitystatus, 'Unknown')
            FROM new_warehouse
        ) AS c(sz, sc, st, wa)
        WHERE NOT EXISTS (
            SELECT 1 FROM dim_inventory_junk j
            WHERE j.storage_zone_id = c.sz AND j.storage_condition = c.sc
              AND j.inventory_status = c.st AND j.warehouse_activity_status = c.wa
        )
    """)
    return _count(con, "dim_inventory_junk") - before


DIM_STEPS = [
    ("dim_medicine (SCD2)", load_dim_medicine),
    ("dim_pharmacy", load_dim_pharmacy),
    ("dim_hospital", load_dim_hospital),
    ("dim_warehouse_lot", load_dim_warehouse_lot),
    ("dim_sales_junk", load_dim_sales_junk),
    ("dim_plant", load_dim_plant),
    ("dim_warehouse", load_dim_warehouse),
    ("dim_carrier", load_dim_carrier),
    ("dim_production_batch", load_dim_production_batch),
    ("dim_inventory_junk", load_dim_inventory_junk),
]