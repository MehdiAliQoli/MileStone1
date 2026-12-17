import argparse

import numpy as np
import pandas as pd

from src.generator import common as c


def generate(rows=3_000, window_days=15, seed=None, *, window_start=None):
    rng = np.random.default_rng(seed)
    src = c.read_seed("04_")
    state = c.load_state()

    fmt = c.detect_format(src["SnapshotDate"])
    seed_max = pd.to_datetime(src["SnapshotDate"], format=fmt, errors="coerce").max()
    last = pd.Timestamp(state.get("warehouse_last_date", seed_max))
    if window_start is not None:
        last = max(last, pd.Timestamp(window_start) - pd.Timedelta(days=1))

    # Sample unique warehouse-medicine-lot combos so each generated day has realistic coverage
    lot_pool = src.drop_duplicates(subset=["WarehouseID", "MedicineID", "WarehouseLotID"])
    per_day = max(1, min(len(lot_pool), rows // max(1, window_days)))
    frames = []
    for day_offset in range(1, window_days + 1):
        snap_dt = last + pd.Timedelta(days=day_offset)
        day_sample = lot_pool.sample(
            n=per_day, replace=False, random_state=int(rng.integers(10**9))
        ).copy()
        day_sample["SnapshotDate"] = snap_dt.strftime(fmt)
        frames.append(day_sample)

    out = pd.concat(frames, ignore_index=True)
    n = len(out)
    out["InventorySnapshotID"] = c.next_ids(
        state, "warehouse_snapshot_id", src["InventorySnapshotID"], n
    )

    snap_dates = pd.to_datetime(out["SnapshotDate"], format=fmt)

    # Distribute DaysToExpiry across 30/60/90-day near-expiry buckets and healthy stock
    bucket_choice = rng.random(n)
    days_to_expiry = np.where(
        bucket_choice < 0.08,
        rng.integers(5, 31, n),      # <= 30 days (critical)
        np.where(
            bucket_choice < 0.18,
            rng.integers(31, 61, n), # 31-60 days (high)
            np.where(
                bucket_choice < 0.30,
                rng.integers(61, 91, n), # 61-90 days (watch)
                rng.integers(91, 540, n),
            ),
        ),
    )
    out["DaysToExpiry"] = days_to_expiry.astype(str)
    out["BatchExpiryDate"] = (snap_dates + pd.to_timedelta(days_to_expiry, unit="D")).dt.strftime(fmt)
    out["NearExpiryFlag"] = np.where(days_to_expiry <= 90, "Y", "N")

    # Stock levels: normal variation + ~8% stockout + ~12% overstock relative to allocated bin capacity
    bin_cap = pd.to_numeric(out["AllocatedBinCapacityPacks"], errors="coerce").fillna(5000).clip(lower=500)
    base_close = pd.to_numeric(out["ClosingQuantityPacks"], errors="coerce").fillna(1500).clip(lower=100)
    stock_mode = rng.random(n)
    closing = np.where(
        stock_mode < 0.08,
        0,                                                           # stockout
        np.where(
            stock_mode < 0.20,
            (bin_cap * rng.uniform(1.05, 1.45, n)).round(),          # overstock
            (base_close * rng.uniform(0.65, 1.25, n)).round().clip(lower=1),
        ),
    )
    reserved = (closing * rng.uniform(0.05, 0.15, n)).round()
    quarantine = np.where(rng.random(n) < 0.05, (closing * 0.1).round(), 0)
    available = np.maximum(closing - reserved - quarantine, 0)

    out["OpeningQuantityPacks"] = c.fmt_num(pd.Series((closing * rng.uniform(0.95, 1.15, n)).round()), 0)
    out["ClosingQuantityPacks"] = c.fmt_num(pd.Series(closing), 0)
    out["ReservedQuantityPacks"] = c.fmt_num(pd.Series(reserved), 0)
    out["QuarantineQuantityPacks"] = c.fmt_num(pd.Series(quarantine), 0)
    out["AvailableQuantityPacks"] = c.fmt_num(pd.Series(available), 0)
    out["StockoutFlag"] = np.where(closing == 0, "Y", "N")

    # FEFO compliance varies realistically by warehouse (~76% to ~95%)
    wh_compliance = {
        "WH001": 0.92,
        "WH002": 0.86,
        "WH003": 0.78,
        "WH004": 0.94,
        "WH005": 0.83,
        "WH006": 0.95,
    }
    probs = out["WarehouseID"].map(wh_compliance).fillna(0.88).to_numpy()
    out["FEFOComplianceFlag"] = np.where(rng.random(n) < probs, "Y", "N")
    out["InventoryStatus"] = np.where(
        closing == 0, "Stockout", np.where(quarantine > 0, "Quarantined", "Available")
    )

    path = c.write_landing(out, "04_warehouse_gen")
    state["warehouse_last_date"] = snap_dates.max().strftime("%Y-%m-%d")
    c.save_state(state)
    ids = out["InventorySnapshotID"]
    c.log_batch(path, n, ids.iloc[0], ids.iloc[-1], snap_dates.min().date(), snap_dates.max().date())
    print(f"[generated] {path.name}: {n} rows, {snap_dates.min().date()} to {snap_dates.max().date()}")
    return path


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, default=3_000)
    ap.add_argument("--window-days", type=int, default=15)
    ap.add_argument("--seed", type=int)
    a = ap.parse_args()
    generate(a.rows, a.window_days, a.seed)
