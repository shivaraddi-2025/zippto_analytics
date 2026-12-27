"""Cross-module reconciliation: Python, DuckDB(SQL) and dashboard inputs must agree."""
from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, CLEAN = ROOT / "data" / "raw", ROOT / "data" / "cleaned"


def run():
    meta = json.loads((CLEAN / "clean_meta.json").read_text())
    con = duckdb.connect()
    pq = (CLEAN / "orders_clean.parquet").as_posix()

    sql_rows = con.execute(f"SELECT COUNT(*) FROM read_parquet('{pq}')").fetchone()[0]
    assert sql_rows == meta["delivered_orders"], f"row mismatch: SQL {sql_rows} vs meta {meta['delivered_orders']}"

    sql_gmv = con.execute(f"SELECT ROUND(SUM(gmv),2) FROM read_parquet('{pq}') WHERE is_since_launch").fetchone()[0]
    py_gmv = round(pd.read_parquet(CLEAN / "orders_clean.parquet").query("is_since_launch")["gmv"].sum(), 2)
    assert sql_gmv == py_gmv, f"GMV mismatch: SQL {sql_gmv} vs pandas {py_gmv}"

    raw = pd.read_csv(RAW / "orders.csv", dtype=str)
    dup = len(raw) - raw["order_id"].nunique()
    utc = int(((raw["source_system"] == "legacy_pos") | raw["created_at"].str.endswith("Z")).sum())
    assert dup == meta["duplicate_rows_removed"], f"Q10 mismatch: {dup} vs {meta['duplicate_rows_removed']}"
    assert utc == meta["utc_rows"], f"Q11 mismatch: {utc} vs {meta['utc_rows']}"

    print(f"OK  delivered_orders={sql_rows}  since_launch_gmv={sql_gmv}  q10={dup}  q11={utc}")


if __name__ == "__main__":
    run()
