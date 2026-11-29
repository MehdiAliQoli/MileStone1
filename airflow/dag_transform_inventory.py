import os
import duckdb
import pandas as pd
from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime, timedelta

def transform_to_duckdb(**context):
    """Read staging tables from PostgreSQL, apply dimensional modeling, and write star schema to DuckDB."""
    # Connect to PostgreSQL staging
    import psycopg2
    pg_conn = psycopg2.connect(host='postgres', dbname='inventory', user='user', password='password')
    pg_cur = pg_conn.cursor()
    # Load staging CSVs into pandas (for demo, assume they are already in Postgres tables)
    tables = ['manufacturing_data', 'delivery_data', 'warehouse_data']
    staging_dfs = {}
    for tbl in tables:
        pg_cur.execute(f"SELECT * FROM {tbl}")
        cols = [desc[0] for desc in pg_cur.description]
        rows = pg_cur.fetchall()
        staging_dfs[tbl] = pd.DataFrame(rows, columns=cols)
    pg_cur.close()
    pg_conn.close()

    # Connect to DuckDB (in‑memory or file) – using a file for persistence
    duckdb_path = os.getenv('DUCKDB_PATH', '/data/duckdb/inventory_mart.duckdb')
    con = duckdb.connect(database=duckdb_path, read_only=False)

    # Create dimensions
    con.execute("""
        CREATE OR REPLACE TABLE dim_medicine AS 
        SELECT DISTINCT medicine_id, therapeutic_class, wholesale_price, retail_price, unit_cost, 
               CAST(NULL AS DATE) AS valid_from, CAST(NULL AS DATE) AS valid_to, TRUE AS is_current 
        FROM manufacturing_data;
    """)
    con.execute("""
        CREATE OR REPLACE TABLE dim_warehouse AS 
        SELECT DISTINCT warehouse_id, region, location FROM warehouse_data;
    """)
    con.execute("""
        CREATE OR REPLACE TABLE dim_date AS 
        SELECT DISTINCT DATE_TRUNC('day', snapshot_date) AS date FROM warehouse_data;
    """)

    # Fact: daily inventory snapshot (stock level per medicine per warehouse)
    con.execute("""
        CREATE OR REPLACE TABLE fact_inventory_snapshot AS 
        SELECT w.warehouse_id, m.medicine_id, w.snapshot_date AS snapshot_date,
               w.stock_level, w.safety_stock
        FROM warehouse_data w
        JOIN dim_medicine m ON w.medicine_id = m.medicine_id;
    """)

    # View: FEFO compliance per warehouse (percentage of SKUs with earliest expiry first-out)
    con.execute("""
        CREATE OR REPLACE VIEW view_fefo_score AS 
        SELECT warehouse_id, AVG(compliance_pct) AS compliance FROM (
            SELECT warehouse_id, 
                   CASE WHEN earliest_expiry = first_out THEN 1 ELSE 0 END AS compliance_pct
            FROM (
                SELECT warehouse_id, medicine_id,
                       MIN(expiry_date) OVER (PARTITION BY warehouse_id, medicine_id) AS earliest_expiry,
                       FIRST_VALUE(expiry_date) OVER (PARTITION BY warehouse_id ORDER BY expiry_date) AS first_out
                FROM warehouse_data
            ) t
        ) sub GROUP BY warehouse_id;
    """)

    # View: Near‑expiry risk matrix (SKUs expiring within 30/60/90 days with risk value)
    con.execute("""
        CREATE OR REPLACE VIEW view_near_expiry AS 
        SELECT medicine_id, warehouse_id, expiry_date,
               CURRENT_DATE AS current_date,
               DATEDIFF('day', CURRENT_DATE, expiry_date) AS days_to_expiry,
               CASE WHEN DATEDIFF('day', CURRENT_DATE, expiry_date) <= 30 THEN 'High'
                    WHEN DATEDIFF('day', CURRENT_DATE, expiry_date) <= 60 THEN 'Medium'
                    ELSE 'Low' END AS risk_level,
               (stock_level * retail_price) * CASE WHEN DATEDIFF('day', CURRENT_DATE, expiry_date) <= 30 THEN 1.5
                                                   WHEN DATEDIFF('day', CURRENT_DATE, expiry_date) <= 60 THEN 1.2
                                                   ELSE 1 END AS risk_value
        FROM warehouse_data
        WHERE expiry_date > CURRENT_DATE;
    """)

    con.close()

    # Log transformation completion
    from airflow.models import Variable
    Variable.set("last_inventory_transform", datetime.utcnow().isoformat())

def default_args():
    return {
        'owner': 'airflow',
        'depends_on_past': False,
        'start_date': datetime(2026, 11, 1),
        'retries': 1,
        'retry_delay': timedelta(minutes=5),
    }

dag = DAG(
    dag_id='dag_transform_inventory',
    default_args=default_args(),
    schedule_interval=None,
    catchup=False,
)

transform_task = PythonOperator(
    task_id='transform_to_duckdb',
    python_callable=transform_to_duckdb,
    dag=dag,
)
