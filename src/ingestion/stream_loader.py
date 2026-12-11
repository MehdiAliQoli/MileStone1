import shutil
import time
from pathlib import Path

import pandas as pd

from src.config import FAILED_DIR, PROCESSED_DIR, SEED_DIR
from src.ingestion.db import get_conn, init_schema
from src.ingestion.loader import clean_col, copy_df, ensure_table, insert_rejects
from src.ingestion.metrics import already_loaded, log_batch, utcnow
from src.ingestion.validators import validate


def _move(path, dest_dir):
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / path.name
    if dest.exists():
        dest = dest_dir / f"{path.stem}_{int(time.time())}{path.suffix}"
    shutil.move(str(path), str(dest))


def _log_stream(conn, row):
    with conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO stream_log (
                stream_name, source_file, asset_type, started_at, ended_at,
                duration_sec, events_read, events_ingested, events_dropped,
                throughput_eps, avg_latency_sec, late_events, breach_events,
                status, error_message
            ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """,
            row,
        )


def stream_ingest_file(path, chunk_size=25_000, move=True):
    """Ingest a 07_ IoT CSV in streaming micro-batches, recording stream_log & load_log."""
    path = Path(path)
    name = path.name
    if already_loaded(name):
        print(f"[skip]   {name} already loaded")
        if move and path.exists():
            _move(path, PROCESSED_DIR)
        return

    init_schema()
    started = utcnow()
    file_size_mb = round(path.stat().st_size / (1024 * 1024), 3)
    table = "stg_iot_streaming"
    total_read = total_loaded = total_rejected = 0

    try:
        conn = get_conn()
        try:
            for chunk in pd.read_csv(path, dtype=str, encoding="utf-8-sig", chunksize=chunk_size):
                mb_start = utcnow()
                t0 = time.perf_counter()
                chunk.columns = [clean_col(c) for c in chunk.columns]
                n_read = len(chunk)
                clean, rejects = validate(chunk, table)
                n_ok, n_bad = len(clean), len(rejects)

                clean["_loaded_at"] = mb_start
                clean["_source_file"] = name

                with conn, conn.cursor() as cur:
                    ensure_table(cur, table, clean.columns)
                    if n_ok:
                        copy_df(cur, table, clean)
                    if n_bad:
                        insert_rejects(cur, name, table, rejects)

                dur = max(time.perf_counter() - t0, 0.001)
                eps = round(n_ok / dur, 1)
                lat = pd.to_numeric(clean.get("datalatencyseconds"), errors="coerce").mean()
                avg_lat = round(float(lat), 2) if pd.notna(lat) else 0.0
                late_cnt = int((clean.get("latearrivalflag", pd.Series(dtype=str)).str.upper() == "Y").sum())
                breach_cnt = int((clean.get("thresholdbreachflag", pd.Series(dtype=str)).str.upper() == "Y").sum())

                assets = clean.get("assettype", pd.Series(dtype=str)).dropna().unique().tolist()
                asset_label = "Mixed" if len(assets) > 1 else (assets[0] if assets else "Unknown")
                streams = clean.get("sourcestream", pd.Series(dtype=str)).dropna().unique().tolist()
                stream_label = streams[0] if len(streams) == 1 else "mqtt/pharma/all"

                _log_stream(
                    conn,
                    (
                        stream_label,
                        name,
                        asset_label,
                        mb_start,
                        utcnow(),
                        dur,
                        n_read,
                        n_ok,
                        n_bad,
                        eps,
                        avg_lat,
                        late_cnt,
                        breach_cnt,
                        "success",
                        None,
                    ),
                )
                total_read += n_read
                total_loaded += n_ok
                total_rejected += n_bad
        finally:
            conn.close()

        dur_all = log_batch(
            name, table, started, "success", total_read, total_loaded, total_rejected,
            file_size_mb=file_size_mb,
        )
        print(
            f"[stream] {name} -> {table} | read={total_read} "
            f"ingested={total_loaded} dropped={total_rejected} | {dur_all:.2f}s"
        )
        if move and path.exists():
            _move(path, PROCESSED_DIR)
    except Exception as e:
        log_batch(
            name, table, started, "failed", total_read, 0, 0, str(e)[:1000],
            file_size_mb=file_size_mb,
        )
        conn = get_conn()
        try:
            _log_stream(
                conn,
                (
                    "mqtt/pharma/all", name, "Unknown", started, utcnow(),
                    0.0, total_read, 0, total_read, 0.0, 0.0, 0, 0, "failed", str(e)[:500],
                ),
            )
        finally:
            conn.close()
        if move and path.exists():
            _move(path, FAILED_DIR)
        raise


def stream_seed():
    for f in sorted(SEED_DIR.glob("07_*.csv")):
        stream_ingest_file(f, move=False)
