import argparse

import numpy as np
import pandas as pd

from src.generator import common as c

QTY_COLS = [
    "PlannedQuantityPacks",
    "ActualQuantityPacks",
    "RejectedQuantityPacks",
    "ReleasedQuantityPacks",
]
COST_COLS = ["LaborCostUSD", "MaterialCostUSD", "OverheadCostUSD"]
OFFSET_DATE_COLS = [
    "PlannedStartDate",
    "PlannedCompletionDate",
    "ActualStartDate",
    "ActualCompletionDate",
    "QualitySampleDate",
    "BatchReleaseDate",
    "ExpiryDate",
]


def generate(rows=100, window_days=30, seed=None, *, window_start=None):
    rng = np.random.default_rng(seed)
    src = c.read_seed("02_")
    state = c.load_state()

    fmt = c.detect_format(src["OrderDate"])
    orig_order = pd.to_datetime(src["OrderDate"], format=fmt, errors="coerce")
    seed_max = orig_order.max()
    last = pd.Timestamp(state.get("mfg_last_date", seed_max))
    if window_start is not None:
        last = max(last, pd.Timestamp(window_start) - pd.Timedelta(days=1))

    idx = rng.integers(0, len(src), size=rows)
    out = src.iloc[idx].reset_index(drop=True)
    base_order = orig_order.iloc[idx].reset_index(drop=True)

    out["ManufacturingOrderID"] = c.next_ids(
        state, "mfg_order_id", src["ManufacturingOrderID"], rows
    )
    out["ProductionBatchID"] = c.next_ids(
        state, "mfg_batch_id", src["ProductionBatchID"], rows
    )

    new_order = pd.Series(
        last + pd.to_timedelta(rng.integers(1, window_days + 1, rows), unit="D")
    )
    shift = new_order - base_order
    out["OrderDate"] = new_order.dt.strftime(fmt)

    for col in OFFSET_DATE_COLS:
        if col in out.columns:
            parsed = pd.to_datetime(out[col], format=fmt, errors="coerce")
            shifted = parsed + shift
            out[col] = shifted.dt.strftime(fmt)

    factor = rng.uniform(0.85, 1.15, rows)
    planned = (pd.to_numeric(out["PlannedQuantityPacks"], errors="coerce") * factor).round().clip(lower=100)
    actual = (planned * rng.uniform(0.95, 1.03, rows)).round().clip(lower=100)
    rejected = (actual * rng.uniform(0.003, 0.035, rows)).round().clip(lower=0)
    released = (actual - rejected).clip(lower=1)

    out["PlannedQuantityPacks"] = c.fmt_num(planned, 0)
    out["ActualQuantityPacks"] = c.fmt_num(actual, 0)
    out["RejectedQuantityPacks"] = c.fmt_num(rejected, 0)
    out["ReleasedQuantityPacks"] = c.fmt_num(released, 0)
    out["YieldPct"] = c.fmt_num((released / actual) * 100.0, 2)

    ratio = (actual / pd.to_numeric(src.iloc[idx]["ActualQuantityPacks"].values, errors="coerce")).clip(lower=0.5, upper=2.0)
    total_cost = pd.Series(0.0, index=out.index)
    for col in COST_COLS:
        val = pd.to_numeric(out[col], errors="coerce").fillna(0.0) * ratio
        out[col] = c.fmt_num(val, 2)
        total_cost = total_cost + val
    out["TotalManufacturingCostUSD"] = c.fmt_num(total_cost, 2)
    out["CostPerReleasedPackUSD"] = c.fmt_num(total_cost / released, 4)

    path = c.write_landing(out, "02_manufacturing_gen")
    state["mfg_last_date"] = new_order.max().strftime("%Y-%m-%d")
    c.save_state(state)
    ids = out["ManufacturingOrderID"]
    c.log_batch(path, rows, ids.iloc[0], ids.iloc[-1], new_order.min().date(), new_order.max().date())
    print(f"[generated] {path.name}: {rows} rows, {new_order.min().date()} to {new_order.max().date()}")
    return path


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, default=100)
    ap.add_argument("--window-days", type=int, default=30)
    ap.add_argument("--seed", type=int)
    a = ap.parse_args()
    generate(a.rows, a.window_days, a.seed)
