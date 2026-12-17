import argparse

import numpy as np
import pandas as pd

from src.generator import common as c


def generate(rows=180, window_days=30, seed=None, *, window_start=None):
    rng = np.random.default_rng(seed)
    src = c.read_seed("03_")
    state = c.load_state()

    fmt = c.detect_format(src["DispatchDate"])
    orig_dispatch = pd.to_datetime(src["DispatchDate"], format=fmt, errors="coerce")
    seed_max = orig_dispatch.max()
    last = pd.Timestamp(state.get("delivery_last_date", seed_max))
    if window_start is not None:
        last = max(last, pd.Timestamp(window_start) - pd.Timedelta(days=1))

    idx = rng.integers(0, len(src), size=rows)
    out = src.iloc[idx].reset_index(drop=True)
    base_dispatch = orig_dispatch.iloc[idx].reset_index(drop=True)

    out["ShipmentID"] = c.next_ids(state, "delivery_shipment_id", src["ShipmentID"], rows)
    out["ShipmentLineNumber"] = "1"

    new_dispatch = pd.Series(
        last + pd.to_timedelta(rng.integers(1, window_days + 1, rows), unit="D")
    )
    shift = new_dispatch - base_dispatch
    out["DispatchDate"] = new_dispatch.dt.strftime(fmt)

    for col in ("PromisedDeliveryDate", "ActualDeliveryDate"):
        parsed = pd.to_datetime(out[col], format=fmt, errors="coerce")
        out[col] = (parsed + shift).dt.strftime(fmt)

    promised = pd.to_datetime(out["PromisedDeliveryDate"], format=fmt, errors="coerce")
    actual = pd.to_datetime(out["ActualDeliveryDate"], format=fmt, errors="coerce")
    on_time = actual <= promised

    shipped = (pd.to_numeric(out["ShippedQuantityPacks"], errors="coerce") * rng.uniform(0.85, 1.15, rows)).round().clip(lower=100)
    damaged = pd.Series(np.where(rng.random(rows) < 0.08, (shipped * rng.uniform(0.002, 0.02, rows)).round(), 0))
    short = pd.Series(np.where(rng.random(rows) < 0.06, (shipped * rng.uniform(0.005, 0.03, rows)).round(), 0))
    received = (shipped - damaged - short).clip(lower=1)
    in_full = received >= shipped
    otif = on_time & in_full

    freight_per_pack = pd.to_numeric(out["FreightCostPerPackUSD"], errors="coerce").fillna(0.20) * rng.uniform(0.95, 1.08, rows)
    freight_cost = shipped * freight_per_pack

    out["ShippedQuantityPacks"] = c.fmt_num(shipped, 0)
    out["ReceivedQuantityPacks"] = c.fmt_num(received, 0)
    out["DamagedQuantityPacks"] = c.fmt_num(damaged, 0)
    out["ShortQuantityPacks"] = c.fmt_num(short, 0)
    out["FreightCostUSD"] = c.fmt_num(freight_cost, 2)
    out["FreightCostPerPackUSD"] = c.fmt_num(freight_per_pack, 4)
    out["OnTimeDeliveryFlag"] = np.where(on_time, "Y", "N")
    out["InFullDeliveryFlag"] = np.where(in_full, "Y", "N")
    out["OTIFFlag"] = np.where(otif, "Y", "N")

    path = c.write_landing(out, "03_manufacturer_delivery_gen")
    state["delivery_last_date"] = new_dispatch.max().strftime("%Y-%m-%d")
    c.save_state(state)
    ids = out["ShipmentID"]
    c.log_batch(path, rows, ids.iloc[0], ids.iloc[-1], new_dispatch.min().date(), new_dispatch.max().date())
    print(f"[generated] {path.name}: {rows} rows, {new_dispatch.min().date()} to {new_dispatch.max().date()}")
    return path


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, default=180)
    ap.add_argument("--window-days", type=int, default=30)
    ap.add_argument("--seed", type=int)
    a = ap.parse_args()
    generate(a.rows, a.window_days, a.seed)
