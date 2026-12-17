import argparse

import numpy as np
import pandas as pd

from src.config import LANDING_DIR, PROCESSED_DIR, SEED_DIR
from src.generator import common as c

TS_FMT = "%Y-%m-%dT%H:%M:%SZ"


def _recent_shipments():
    """Collect ShipmentID + SSCC18 pairs from seed and generated 03_ delivery files."""
    frames = []
    for folder in (SEED_DIR, PROCESSED_DIR, LANDING_DIR):
        for path in sorted(folder.glob("03_*.csv")):
            try:
                df = pd.read_csv(path, usecols=["ShipmentID", "SSCC18"], dtype=str)
                frames.append(df.dropna(subset=["ShipmentID"]))
            except Exception:
                continue
    if not frames:
        return pd.DataFrame(columns=["ShipmentID", "SSCC18"])
    combined = pd.concat(frames, ignore_index=True).drop_duplicates(subset=["ShipmentID"])
    return combined


def generate(rows=6_000, window_days=7, seed=None, *, window_start=None, shipment_file=None):
    rng = np.random.default_rng(seed)
    src = c.read_seed("07_")
    state = c.load_state()

    orig_ts = pd.to_datetime(src["EventTimestampUTC"], utc=True, errors="coerce")
    seed_max = orig_ts.max()
    last = pd.Timestamp(state.get("iot_last_ts", seed_max))
    if last.tzinfo is None:
        last = last.tz_localize("UTC")
    if window_start is not None:
        last = max(last, pd.Timestamp(window_start, tz="UTC") - pd.Timedelta(hours=1))

    idx = rng.integers(0, len(src), size=rows)
    out = src.iloc[idx].reset_index(drop=True)

    out["SensorReadingID"] = c.next_ids(
        state, "iot_reading_id", src["SensorReadingID"], rows
    )
    seq_start = int(state.get("iot_seq_num", 300_000)) + 1
    state["iot_seq_num"] = seq_start + rows - 1
    out["EventSequenceNumber"] = [str(seq_start + i) for i in range(rows)]

    # Advance timestamps in hourly/minute increments across the new window
    offset_hours = rng.integers(1, window_days * 24 + 1, rows)
    offset_mins = rng.integers(0, 60, rows)
    event_ts = pd.Series(
        last + pd.to_timedelta(offset_hours, unit="h") + pd.to_timedelta(offset_mins, unit="m")
    )
    latency_sec = rng.integers(3, 180, rows)
    late_mask = rng.random(rows) < 0.06
    latency_sec = np.where(late_mask, rng.integers(300, 1200, rows), latency_sec)
    ingest_ts = event_ts + pd.to_timedelta(latency_sec, unit="s")

    out["EventTimestampUTC"] = event_ts.dt.strftime(TS_FMT)
    out["IngestionTimestampUTC"] = ingest_ts.dt.strftime(TS_FMT)
    out["DataLatencySeconds"] = latency_sec.astype(str)
    out["LateArrivalFlag"] = np.where(late_mask, "Y", "N")

    # Link Shipment sensor rows to the latest known ShipmentIDs (so new deliveries get telemetry)
    if shipment_file is None:
        ship_pool = _recent_shipments()
    else:
        ship_pool = pd.read_csv(shipment_file, usecols=["ShipmentID", "SSCC18"], dtype=str)
    is_ship = out["AssetType"] == "Shipment"
    if len(ship_pool) > 0 and is_ship.any():
        pick = rng.integers(0, len(ship_pool), size=int(is_ship.sum()))
        chosen = ship_pool.iloc[pick].reset_index(drop=True)
        out.loc[is_ship, "ShipmentID"] = chosen["ShipmentID"].values
        out.loc[is_ship, "SSCC18"] = chosen["SSCC18"].values

    # Temperature & humidity simulation with realistic ~7% thermal excursions
    t_min = pd.to_numeric(out["StorageMinTempC"], errors="coerce").fillna(2.0)
    t_max = pd.to_numeric(out["StorageMaxTempC"], errors="coerce").fillna(8.0)
    h_max = pd.to_numeric(out["MaxHumidityPct"], errors="coerce").fillna(65.0)
    midpoint = (t_min + t_max) / 2.0
    span = ((t_max - t_min) / 2.0).clip(lower=1.0)

    excursion_roll = rng.random(rows)
    hot_breach = excursion_roll < 0.055
    cold_breach = (excursion_roll >= 0.055) & (excursion_roll < 0.075)
    temp_c = pd.Series(
        np.where(
            hot_breach,
            t_max + rng.uniform(0.8, 5.5, rows),
            np.where(
                cold_breach,
                t_min - rng.uniform(0.5, 3.0, rows),
                midpoint + rng.uniform(-0.75, 0.75, rows) * span,
            ),
        )
    ).round(2)

    hum_breach = rng.random(rows) < 0.04
    hum_pct = pd.Series(
        np.where(
            hum_breach,
            (h_max + rng.uniform(2.0, 14.0, rows)).clip(upper=99.0),
            rng.uniform(35.0, 62.0, rows),
        )
    ).round(2)

    temp_breach_flag = (temp_c < t_min) | (temp_c > t_max)
    hum_breach_flag = hum_pct > h_max
    any_breach = temp_breach_flag | hum_breach_flag

    door_open = np.where(is_ship, rng.random(rows) < 0.06, rng.random(rows) < 0.03)
    shock_g = pd.Series(
        np.where(
            is_ship & (rng.random(rows) < 0.05),
            rng.uniform(0.25, 1.4, rows),
            rng.uniform(0.01, 0.12, rows),
        )
    ).round(3)
    battery = pd.Series(
        np.where(rng.random(rows) < 0.04, rng.uniform(8.0, 22.0, rows), rng.uniform(55.0, 100.0, rows))
    ).round(1)

    severity = np.where(
        temp_breach_flag & ((temp_c - t_max > 2.5) | (t_min - temp_c > 1.5)),
        "Critical",
        np.where(any_breach, "Warning", "Normal"),
    )

    out["TemperatureC"] = c.fmt_num(temp_c, 2)
    out["RelativeHumidityPct"] = c.fmt_num(hum_pct, 2)
    out["DoorOpenFlag"] = np.where(door_open, "Y", "N")
    out["ShockG"] = c.fmt_num(shock_g, 3)
    out["BatteryLevelPct"] = c.fmt_num(battery, 1)
    out["TemperatureBreachFlag"] = np.where(temp_breach_flag, "Y", "N")
    out["HumidityBreachFlag"] = np.where(hum_breach_flag, "Y", "N")
    out["ThresholdBreachFlag"] = np.where(any_breach, "Y", "N")
    out["AlertSeverity"] = severity
    out["ReadingQuality"] = "Valid"

    path = c.write_landing(out, "07_iot_streaming_gen")
    state["iot_last_ts"] = event_ts.max().strftime(TS_FMT)
    c.save_state(state)
    ids = out["SensorReadingID"]
    c.log_batch(path, rows, ids.iloc[0], ids.iloc[-1], event_ts.min().date(), event_ts.max().date())
    print(f"[generated] {path.name}: {rows} rows, {event_ts.min().date()} to {event_ts.max().date()}")
    return path


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, default=6_000)
    ap.add_argument("--window-days", type=int, default=7)
    ap.add_argument("--seed", type=int)
    a = ap.parse_args()
    generate(a.rows, a.window_days, a.seed)
