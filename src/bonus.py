"""Bonus - (a) do night users order more during the day? (b) 4-week night demand forecast."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "cleaned"


def night_users_daytime_behaviour():
    o = pd.read_parquet(CLEAN / "orders_clean.parquet")
    o = o[o["is_since_launch"]]
    night_buyers = set(o.loc[o["is_night"], "customer_id"])
    o = o.assign(night_buyer=o["customer_id"].isin(night_buyers))
    day = o[~o["is_night"]]
    g = (day.groupby("night_buyer")
         .agg(day_orders=("order_id", "count"), day_users=("customer_id", "nunique"),
              day_gmv=("gmv", "sum")).reset_index())
    g["day_orders_per_user"] = g["day_orders"] / g["day_users"]
    g["label"] = g["night_buyer"].map({True: "night_buyer", False: "non_night_buyer"})
    g.to_csv(CLEAN / "bonus_night_users_daytime.csv", index=False)
    return g


def forecast_night_demand(horizon_days: int = 28):
    o = pd.read_parquet(CLEAN / "orders_clean.parquet")
    daily = (o[o["is_night"]].groupby("ist_date").size().rename("night_orders").reset_index().sort_values("ist_date"))
    x = np.arange(len(daily), dtype=float)
    y = daily["night_orders"].to_numpy(dtype=float)
    trend = np.polyfit(x, y, 1)
    resid = pd.Series(y - np.polyval(trend, x), index=daily["ist_date"])
    seasonal = resid.groupby(resid.index.dayofweek).mean()
    fut_x = np.arange(len(daily), len(daily) + horizon_days, dtype=float)
    fut_dates = pd.date_range(daily["ist_date"].max() + pd.Timedelta(days=1), periods=horizon_days)
    base = np.polyval(trend, fut_x) + seasonal.reindex(fut_dates.dayofweek).to_numpy()
    out = pd.DataFrame({"ist_date": fut_dates, "forecast_night_orders": np.round(np.clip(base, 0, None)).astype(int)})
    out.to_csv(CLEAN / "bonus_night_forecast.csv", index=False)
    return out


if __name__ == "__main__":
    print(night_users_daytime_behaviour().to_string(index=False))
    print(forecast_night_demand().head(7).to_string(index=False))
