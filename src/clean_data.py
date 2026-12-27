"""M1 - Data quality: dedupe, UTC->IST conversion, city normalization, refunds, test/status filtering."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, CLEAN, QUAL = ROOT / "data" / "raw", ROOT / "data" / "cleaned", ROOT / "data" / "quality"
LAUNCH = pd.Timestamp("2026-09-28")
WEEK0 = pd.Timestamp("2026-08-03")

CITY_MAP = {
    "bengaluru": "Bengaluru", "blr": "Bengaluru", "bangalore": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}


def norm_city(value):
    if pd.isna(value):
        return value
    return CITY_MAP.get(str(value).strip().lower(), str(value).strip().title())


def load_orders() -> pd.DataFrame:
    df = pd.read_csv(RAW / "orders.csv", dtype=str)
    for col in ("gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["discount"] = df["discount"].fillna(0.0)
    df["delivery_fee"] = df["delivery_fee"].fillna(0.0)
    df["is_test"] = df["is_test"].astype(str).str.strip().str.lower().eq("true")
    return df


def run() -> pd.DataFrame:
    CLEAN.mkdir(parents=True, exist_ok=True)
    QUAL.mkdir(parents=True, exist_ok=True)
    df = load_orders()
    raw_rows = len(df)

    # --- city spellings ---
    city_raw = df["city"].astype(str)
    df["city"] = df["city"].map(norm_city)
    city_fixed = int((city_raw.str.strip().str.lower() != df["city"].astype(str).str.strip().str.lower()).sum())

    # --- UTC vs IST: legacy_pos rows are UTC ('...Z'), app rows are already IST ---
    created = df["created_at"].astype(str).str.strip()
    is_utc = created.str.endswith("Z") | df["source_system"].eq("legacy_pos")
    utc_rows = int(is_utc.sum())
    naive = pd.to_datetime(created.str.replace("Z", "", regex=False), errors="coerce", format="mixed")
    df["created_at_ist"] = naive + pd.to_timedelta(np.where(is_utc, 5.5 * 3600.0, 0.0), unit="s")

    # --- duplicates (Q10): counted on raw rows, before any other filter ---
    dup_mask = df.duplicated(subset=["order_id"], keep="first")
    dup_removed = int(dup_mask.sum())
    df = df[~dup_mask].copy()

    # --- test orders ---
    test_rows = int(df["is_test"].sum())
    df = df[~df["is_test"]].copy()

    # --- refunds: separate negative rows linked by base order_id (never standalone orders) ---
    refunded = df[df["status"].eq("REFUNDED")].copy()
    refunded["base_order_id"] = refunded["order_id"].str.replace("-R", "", regex=False)
    refunded["refund_gmv"] = refunded["gmv"].abs()
    refunds = refunded[["order_id", "base_order_id", "customer_id", "city", "created_at_ist", "refund_gmv"]]
    refunds.to_parquet(CLEAN / "refunds.parquet", index=False)

    # --- delivered scope ---
    delivered = df[df["status"].eq("DELIVERED") & df["gmv"].gt(0)].copy()
    non_delivered = int(len(df) - len(delivered) - len(refunded))

    delivered["hour"] = delivered["created_at_ist"].dt.hour.astype(int)
    delivered["ist_date"] = delivered["created_at_ist"].dt.normalize()
    delivered["is_night"] = delivered["hour"].between(0, 3)
    delivered["is_since_launch"] = delivered["created_at_ist"] >= LAUNCH
    delivered["week"] = ((delivered["ist_date"] - WEEK0).dt.days // 7 + 1).astype(int)
    delivered["net_revenue"] = 0.22 * (delivered["gmv"] - delivered["discount"]) + delivered["delivery_fee"]
    delivered.to_parquet(CLEAN / "orders_clean.parquet", index=False)

    audit = pd.DataFrame([
        {"issue": "duplicate_order_rows", "affected_rows": dup_removed,
         "fix": "drop duplicates on order_id (keep first)", "before_count": raw_rows, "after_count": raw_rows - dup_removed},
        {"issue": "utc_timestamps", "affected_rows": utc_rows,
         "fix": "convert UTC->IST (+05:30) before night/day bucketing", "before_count": raw_rows, "after_count": raw_rows},
        {"issue": "city_spelling_variants", "affected_rows": city_fixed,
         "fix": "normalize to 4 canonical cities", "before_count": raw_rows, "after_count": raw_rows},
        {"issue": "test_orders", "affected_rows": test_rows,
         "fix": "exclude is_test == True", "before_count": raw_rows, "after_count": raw_rows - test_rows},
        {"issue": "refund_negative_rows", "affected_rows": len(refunds),
         "fix": "separate, link by base order_id, not standalone orders", "before_count": raw_rows, "after_count": raw_rows},
        {"issue": "non_delivered_orders", "affected_rows": non_delivered,
         "fix": "keep DELIVERED only", "before_count": raw_rows, "after_count": int(len(delivered))},
    ])
    audit.to_csv(QUAL / "data_quality_audit.csv", index=False)

    meta = {"raw_rows": raw_rows, "utc_rows": utc_rows, "duplicate_rows_removed": dup_removed,
            "delivered_orders": int(len(delivered)), "refund_rows": int(len(refunds))}
    (CLEAN / "clean_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))
    return delivered


if __name__ == "__main__":
    run()
