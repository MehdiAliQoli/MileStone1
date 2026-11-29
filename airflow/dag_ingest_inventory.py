import os
import pandas as pd
import psycopg2
from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime, timedelta

def ingest_files(**context):
    """Watch landing folder for new CSVs (manufacturing, delivery, warehouse) and load into PostgreSQL staging tables."""
    landing_dir = os.getenv('LANDING_DIR', '/data/landing')
    conn = psycopg2.connect(host='postgres', dbname='inventory', user='user', password='password')
    cur = conn.cursor()
    for filename in os.listdir(landing_dir):
        if filename.endswith('.csv'):
            path = os.path.join(landing_dir, filename)
            df = pd.read_csv(path)
            table = os.path.splitext(filename)[0]
            # Simple load: replace table each run for demo purposes
            df.to_sql(table, con=conn, if_exists='replace', index=False)
            cur.execute(f"INSERT INTO load_log (file_name, rows, load_time) VALUES (%s, %s, NOW())", (filename, len(df)))
            conn.commit()
    cur.close()
    conn.close()

def trigger_transform(**context):
    # Placeholder: In real setup this would trigger dag_transform_inventory via TriggerDagRunOperator
    pass

def default_args():
    return {
        'owner': 'airflow',
        'depends_on_past': False,
        'start_date': datetime(2026, 11, 1),
        'retries': 1,
        'retry_delay': timedelta(minutes=5),
    }

dag = DAG(
    dag_id='dag_ingest_inventory',
    default_args=default_args(),
    schedule_interval=None,
    catchup=False,
)

ingest_task = PythonOperator(
    task_id='ingest_landing_files',
    python_callable=ingest_files,
    dag=dag,
)

trigger_task = PythonOperator(
    task_id='trigger_transform',
    python_callable=trigger_transform,
    dag=dag,
)

ingest_task >> trigger_task
