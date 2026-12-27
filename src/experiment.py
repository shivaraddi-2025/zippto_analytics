"""M4 - Free-delivery vs control readout: SRM, balance, conversion/frequency/AOV/margin, novelty."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.stats.proportion as smp
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
RAW, CLEAN = ROOT / "data" / "raw", ROOT / "data" / "cleaned"


def mean_ci(x):
    x = np.asarray(x, dtype=float)
    n = len(x)
    se = x.std(ddof=1) / np.sqrt(n) if n > 1 else np.nan
    return float(x.mean()), float(x.mean() - 1.96 * se), float(x.mean() + 1.96 * se)


def prop_ci(a, n):
    lo, hi = smp.proportion_confint(a, n, method="wilson")
    return float(a / n), float(lo), float(hi)


def run():
    orders = pd.read_parquet(CLEAN / "orders_clean.parquet")
    assign = pd.read_csv(RAW / "experiment_assignment.csv")
    sl = orders[orders["is_since_launch"]]
    night = sl[sl["is_night"]]

    # ---- SRM: assigned counts vs 50/50 ----
    counts = assign["experiment_group"].value_counts()
    total = int(counts.sum())
    obs = [int(counts.get("free_delivery", 0)), int(counts.get("control", 0))]
    chi2, srm_p = stats.chisquare(obs, [total / 2, total / 2])

    # ---- per assigned user: night orders, gmv, cm ----
    pu = (night.groupby("customer_id")
          .agg(night_orders=("order_id", "count"), gmv=("gmv", "sum"), cm=("net_revenue", "sum"))
          .reset_index())
    df = assign.merge(pu, on="customer_id", how="left")
    df[["night_orders", "gmv", "cm"]] = df[["night_orders", "gmv", "cm"]].fillna(0.0)
    free, ctrl = df[df["experiment_group"] == "free_delivery"], df[df["experiment_group"] == "control"]

    results = [{"metric": "srm_chi2", "free": chi2, "control": np.nan, "p_value": srm_p, "lift_pct": np.nan}]

    # conversion (% of assigned users with >=1 night order)
    af, ac = int((free["night_orders"] > 0).sum()), int((ctrl["night_orders"] > 0).sum())
    cf, lf, hf = prop_ci(af, len(free))
    cc, lc, hc = prop_ci(ac, len(ctrl))
    conv_p = smp.proportions_ztest([af, ac], [len(free), len(ctrl)])[1]
    results.append({"metric": "conversion", "free": cf, "control": cc, "p_value": conv_p,
                    "lift_pct": 100 * (cf - cc) / cc, "free_ci95": [lf, hf], "control_ci95": [lc, hc]})

    # frequency / AOV / margin (means, Welch t-test, 95% CI)
    specs = [("freq_per_user", "night_orders", False),
             ("aov_night", "gmv", True),
             ("margin_per_night_order", "cm", True)]
    for label, col, buyers_only in specs:
        f = free[free["night_orders"] > 0] if buyers_only else free
        c = ctrl[ctrl["night_orders"] > 0] if buyers_only else ctrl
        fm, flo, fhi = mean_ci(f[col].values)
        cm, clo, chi_ = mean_ci(c[col].values)
        p = stats.ttest_ind(f[col].values, c[col].values, equal_var=False).pvalue
        results.append({"metric": label, "free": fm, "control": cm, "p_value": p,
                        "lift_pct": 100 * (fm - cm) / cm if cm else np.nan,
                        "free_ci95": [flo, fhi], "control_ci95": [clo, chi_]})
    out = pd.DataFrame(results)
    out.to_csv(CLEAN / "experiment_results.csv", index=False)

    # balance check: city + pre-launch order counts per group
    pre = orders[~orders["is_since_launch"]].groupby("customer_id").size().rename("pre_launch_orders")
    bal = assign.merge(pre, on="customer_id", how="left").fillna({"pre_launch_orders": 0})
    bal_city = (bal.merge(orders[["customer_id", "city"]].drop_duplicates("customer_id"), on="customer_id")
                .groupby(["experiment_group", "city"]).size().unstack(fill_value=0))
    bal_city.to_csv(CLEAN / "experiment_balance_city.csv")

    # novelty: night orders per user by week
    wk = (night.merge(assign, on="customer_id").groupby(["week", "experiment_group"]).size().unstack(fill_value=0))
    wk_rate = wk.div(assign.groupby("experiment_group").size(), axis=1)
    wk_rate.to_csv(CLEAN / "experiment_novelty.csv")

    print(out.to_string(index=False))
    print("\nbalance by city:\n", bal_city.to_string())
    print("\nnovelty (night orders/user/week):\n", wk_rate.to_string())
    return out


if __name__ == "__main__":
    run()
