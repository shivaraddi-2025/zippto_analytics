"""M2 - Unit economics: contribution margin per order by hour band (hourly + night/day) and city."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, CLEAN = ROOT / "data" / "raw", ROOT / "data" / "cleaned"
LAUNCH = pd.Timestamp("2026-09-28")


def load_costs():
    sheet = json.loads((RAW / "cost_sheet.json").read_text())
    rider = pd.read_csv(RAW / "cost_rider_by_hour.csv")
    rider_map = dict(zip(rider["hour"].astype(int), rider["rider_cost_per_order"].astype(float)))
    packing = float(sheet["packaging_cost_per_order"])
    night_store = float(sheet["night_store_cost_per_store_per_night_inr"])
    return rider_map, packing, night_store


def run():
    orders = pd.read_parquet(CLEAN / "orders_clean.parquet")
    stores = pd.read_csv(RAW / "stores.csv")
    stores["night_enabled"] = stores["night_enabled"].astype(str).str.lower().eq("true")
    rider_map, packing, night_store = load_costs()

    o = orders.copy()
    o["rider_cost"] = o["hour"].map(rider_map)
    o["order_cm"] = o["net_revenue"] - o["rider_cost"] - packing

    # store_id x night_date spine: every night-enabled store x every night since launch
    night_enabled = stores.loc[stores["night_enabled"], ["store_id", "city"]]
    dates = pd.date_range(LAUNCH, o["ist_date"].max(), freq="D")
    spine = night_enabled.merge(pd.DataFrame({"ist_date": dates}), how="cross")
    night_agg = (o[o["is_night"] & o["is_since_launch"]]
                 .groupby(["store_id", "ist_date"])
                 .agg(night_orders=("order_id", "count"), order_cm=("order_cm", "sum"))
                 .reset_index())
    spine = spine.merge(night_agg, on=["store_id", "ist_date"], how="left")
    spine[["night_orders", "order_cm"]] = spine[["night_orders", "order_cm"]].fillna(0.0)
    spine["store_night_cm"] = spine["order_cm"] - night_store
    spine.to_csv(CLEAN / "store_night_spine.csv", index=False)
    zero_nights = int((spine["night_orders"] == 0).sum())

    # hourly table (all cleaned orders)
    by_hour = (o.groupby("hour")
               .agg(orders=("order_id", "count"), gmv=("gmv", "sum"),
                    net_revenue=("net_revenue", "sum"), order_cm=("order_cm", "sum"))
               .reset_index())
    by_hour["cm_per_order"] = by_hour["order_cm"] / by_hour["orders"]
    by_hour["is_night"] = by_hour["hour"].between(0, 3)
    by_hour.to_csv(CLEAN / "margin_by_hour.csv", index=False)

    # night vs day since launch (night includes zero-order store-nights cost)
    sl = o[o["is_since_launch"]]
    night_n = int(sl["is_night"].sum())
    night_order_cm = float(sl.loc[sl["is_night"], "order_cm"].sum())
    night_cost_total = night_store * len(spine)
    night_cm = night_order_cm - night_cost_total
    day_cm = float(sl.loc[~sl["is_night"], "order_cm"].sum())
    day_n = int((~sl["is_night"]).sum())
    night_day = pd.DataFrame([
        {"band": "night", "orders": night_n, "cm_per_order": night_cm / night_n,
         "night_store_cost": night_cost_total, "total_cm": night_cm, "zero_order_store_nights": zero_nights},
        {"band": "day", "orders": day_n, "cm_per_order": day_cm / day_n,
         "night_store_cost": 0.0, "total_cm": day_cm, "zero_order_store_nights": 0},
    ])
    night_day.to_csv(CLEAN / "margin_night_day.csv", index=False)

    # by city since launch
    rows = []
    for city, sub in sl.groupby("city"):
        n_night = int(sub["is_night"].sum())
        n_day = int((~sub["is_night"]).sum())
        night_ord_cm = float(sub.loc[sub["is_night"], "order_cm"].sum())
        city_spine_n = int((spine["city"] == city).sum())
        city_night_cm = night_ord_cm - night_store * city_spine_n
        day_ord_cm = float(sub.loc[~sub["is_night"], "order_cm"].sum())
        rows.append({"city": city, "night_orders": n_night,
                     "night_cm_per_order": city_night_cm / n_night if n_night else None,
                     "day_orders": n_day, "day_cm_per_order": day_ord_cm / n_day if n_day else None})
    pd.DataFrame(rows).to_csv(CLEAN / "margin_by_city.csv", index=False)

    print(night_day.to_string(index=False))
    print(f"night margin-positive: {night_cm > 0}")
    return night_day


if __name__ == "__main__":
    run()
