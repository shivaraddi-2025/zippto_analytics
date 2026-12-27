"""FastAPI backend: exposes the Zippto Night Owl analysis to the React dashboard.

Reads the artifacts produced by the Python pipeline (data/cleaned, data/quality)
through DuckDB, and serves filter-aware JSON endpoints.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Optional

import duckdb
import pandas as pd
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from mysql_db import read_table
from sqlalchemy.exc import SQLAlchemyError

RAW, CLEAN, QUAL = ROOT / "data" / "raw", ROOT / "data" / "cleaned", ROOT / "data" / "quality"

ORDERS_PQ = (CLEAN / "orders_clean.parquet").as_posix()
REFUNDS_PQ = (CLEAN / "refunds.parquet").as_posix()
RIDER_CSV = (RAW / "cost_rider_by_hour.csv").as_posix()
ASSIGN_CSV = (RAW / "experiment_assignment.csv").as_posix()
STORES_CSV = (RAW / "stores.csv").as_posix()

PACKAGING = 7.0  # packaging cost per order (Rs)

app = FastAPI(title="Zippto Night Owl API", version="1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def con() -> duckdb.DuckDBPyConnection:
    """A fresh DuckDB connection with MySQL-backed views when configured."""
    c = duckdb.connect()
    if os.environ.get("MYSQL_PASSWORD"):
        try:
            orders_df = read_table("orders_clean")
            rider_df = read_table("cost_rider_by_hour")
            assignment_df = read_table("experiment_assignment")
            stores_df = read_table("stores")
        except (RuntimeError, SQLAlchemyError, FileNotFoundError):
            orders_df = rider_df = assignment_df = stores_df = None
        if orders_df is not None:
            c.register("orders_source", orders_df)
            c.register("rider_source", rider_df)
            c.register("experiment_assignment", assignment_df)
            c.register("stores", stores_df)
            c.execute(
                f"""
                CREATE VIEW orders AS
                SELECT o.*, (o.net_revenue - COALESCE(r.rider_cost_per_order, 0) - {PACKAGING}) AS cm
                FROM orders_source o
                LEFT JOIN rider_source r USING (hour);
                """
            )
            return c

    c.execute(
        f"""
        CREATE VIEW orders AS
        SELECT o.*, (o.net_revenue - COALESCE(r.rider_cost_per_order, 0) - {PACKAGING}) AS cm
        FROM read_parquet('{ORDERS_PQ}') o
        LEFT JOIN read_csv_auto('{RIDER_CSV}') r USING (hour);
        CREATE VIEW experiment_assignment AS
        SELECT * FROM read_csv_auto('{ASSIGN_CSV}');
        CREATE VIEW stores AS
        SELECT * FROM read_csv_auto('{STORES_CSV}');
        """
    )
    return c


def _records(df: pd.DataFrame) -> list[dict[str, Any]]:
    return json.loads(df.to_json(orient="records"))


def _csv_records(path: Path) -> list[dict[str, Any]]:
    if os.environ.get("MYSQL_PASSWORD"):
        try:
            return _records(read_table(path.stem))
        except (RuntimeError, SQLAlchemyError, FileNotFoundError):
            pass
    return _records(pd.read_csv(path)) if path.exists() else []


def _where(cities: list[str], band: str, groups: list[str],
           week_min: Optional[int], week_max: Optional[int]) -> tuple[str, list[Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if cities:
        clauses.append(f"city IN ({', '.join(['?'] * len(cities))})")
        params += cities
    if band == "night":
        clauses.append("is_night")
    elif band == "day":
        clauses.append("NOT is_night")
    if week_min is not None:
        clauses.append("week >= ?")
        params.append(week_min)
    if week_max is not None:
        clauses.append("week <= ?")
        params.append(week_max)
    if groups:
        clauses.append(
            "customer_id IN (SELECT customer_id FROM experiment_assignment "
            f"WHERE experiment_group IN ({', '.join(['?'] * len(groups))}))"
        )
        params += groups
    return ("WHERE " + " AND ".join(clauses) if clauses else ""), params


def _split(value: str) -> list[str]:
    return [s for s in (value or "").split(",") if s]


@app.get("/api/health")
def health() -> dict[str, str]:
    source = "mysql" if os.environ.get("MYSQL_PASSWORD") else "local"
    return {"status": "ok", "data_source": source}


@app.get("/api/meta")
def meta() -> dict[str, Any]:
    c = con()
    wmin, wmax = c.execute("SELECT MIN(week), MAX(week) FROM orders").fetchone()
    cities = [r[0] for r in c.execute("SELECT DISTINCT city FROM orders ORDER BY city").fetchall()]
    clean: dict[str, Any] = {}
    p = CLEAN / "clean_meta.json"
    if p.exists():
        clean = json.loads(p.read_text())
    return {"cities": cities, "week_min": int(wmin), "week_max": int(wmax),
            "groups": ["free_delivery", "control"], "clean_meta": clean}


@app.get("/api/overview")
def overview(cities: str = "", band: str = "all", groups: str = "",
             week_min: Optional[int] = None, week_max: Optional[int] = None) -> dict[str, float]:
    clause, params = _where(_split(cities), band, _split(groups), week_min, week_max)
    row = con().execute(
        f"""
        WITH sel AS (SELECT * FROM orders {clause}),
             per AS (SELECT customer_id, COUNT(*) AS n FROM sel GROUP BY 1)
        SELECT
          (SELECT COUNT(*) FROM sel),
          (SELECT COALESCE(SUM(gmv), 0) FROM sel),
          (SELECT COALESCE(AVG(gmv), 0) FROM sel),
          (SELECT COALESCE(AVG(cm), 0) FROM sel),
          (SELECT COUNT(*) FROM sel WHERE delivered_minutes <= promised_minutes),
          (SELECT COUNT(*) FROM per),
          (SELECT COUNT(*) FROM per WHERE n >= 2)
        """,
        params,
    ).fetchone()
    orders, gmv, aov, cm_per_order, on_time, customers, repeat = row
    return {
        "orders": orders,
        "gmv": gmv,
        "aov": aov,
        "cm_per_order": cm_per_order,
        "on_time_rate": (100.0 * on_time / orders) if orders else 0.0,
        "customers": customers,
        "repeat_rate": (100.0 * repeat / customers) if customers else 0.0,
    }


@app.get("/api/margin/night-day")
def margin_night_day(cities: str = "", band: str = "all", groups: str = "",
                     week_min: Optional[int] = None, week_max: Optional[int] = None) -> list[dict[str, Any]]:
    cities_l, groups_l = _split(cities), _split(groups)
    # Order scope: city + experiment group + week (band handled below so we can show both rows).
    main_clause, main_params = _where(cities_l, "all", groups_l, week_min, week_max)
    # Store-night spine scope: same city + week, but NOT the group/band filters.
    date_clause, date_params = _where(cities_l, "all", [], week_min, week_max)
    date_where = (date_clause + " AND is_since_launch") if date_clause else "WHERE is_since_launch"
    store_filter, store_params = "", []
    if cities_l:
        store_filter = f"AND city IN ({', '.join(['?'] * len(cities_l))})"
        store_params = list(cities_l)

    sql = f"""
    WITH sel AS (SELECT * FROM orders {main_clause}),
         night AS (
            SELECT SUM(cm) AS cm_sum, COUNT(*) AS n
            FROM sel WHERE is_night AND is_since_launch
         ),
         dates AS (SELECT DISTINCT ist_date FROM orders {date_where}),
         stores AS (SELECT store_id FROM stores WHERE night_enabled {store_filter}),
         spine AS (SELECT COUNT(*) AS c FROM stores CROSS JOIN dates),
         day AS (
            SELECT AVG(cm) AS cm_per, COUNT(*) AS n
            FROM sel WHERE NOT is_night AND is_since_launch
         )
    SELECT n.cm_sum, n.n, s.c, d.cm_per, d.n FROM night n, spine s, day d
    """
    cm_sum, n_night, spine_c, day_cm, n_day = con().execute(
        sql, main_params + date_params + store_params
    ).fetchone()
    night_cm = (cm_sum or 0.0) - 2300.0 * (spine_c or 0)
    rows = [
        {"band": "night", "orders": int(n_night or 0),
         "cm_per_order": (night_cm / n_night) if n_night else 0.0,
         "night_store_cost": 2300.0 * (spine_c or 0),
         "total_cm": night_cm, "zero_order_store_nights": 0},
        {"band": "day", "orders": int(n_day or 0),
         "cm_per_order": float(day_cm or 0.0) if n_day else 0.0,
         "night_store_cost": 0.0,
         "total_cm": float(day_cm or 0.0) * (n_day or 0), "zero_order_store_nights": 0},
    ]
    if band == "night":
        return [r for r in rows if r["band"] == "night"]
    if band == "day":
        return [r for r in rows if r["band"] == "day"]
    return rows


@app.get("/api/margin/by-city")
def margin_by_city(cities: str = "", band: str = "all", groups: str = "",
                   week_min: Optional[int] = None, week_max: Optional[int] = None) -> list[dict[str, Any]]:
    cities_l, groups_l = _split(cities), _split(groups)
    main_clause, main_params = _where(cities_l, "all", groups_l, week_min, week_max)
    date_clause, date_params = _where(cities_l, "all", [], week_min, week_max)
    date_where = (date_clause + " AND is_since_launch") if date_clause else "WHERE is_since_launch"
    store_filter, store_params = "", []
    if cities_l:
        store_filter = f"AND city IN ({', '.join(['?'] * len(cities_l))})"
        store_params = list(cities_l)

    sql = f"""
    WITH sel AS (SELECT * FROM orders {main_clause}),
         night AS (SELECT city, SUM(cm) AS cm_sum, COUNT(*) AS n FROM sel WHERE is_night AND is_since_launch GROUP BY city),
         day AS (SELECT city, AVG(cm) AS cm_per, COUNT(*) AS n FROM sel WHERE NOT is_night AND is_since_launch GROUP BY city),
         dates AS (SELECT DISTINCT ist_date FROM orders {date_where}),
         stores AS (SELECT city, store_id FROM stores WHERE night_enabled {store_filter}),
         spine AS (SELECT s.city AS city, COUNT(*) AS c FROM stores s CROSS JOIN dates d GROUP BY s.city),
         allc AS (SELECT city FROM night UNION SELECT city FROM day UNION SELECT city FROM spine)
    SELECT a.city,
           COALESCE(night.cm_sum, 0), COALESCE(night.n, 0), COALESCE(spine.c, 0),
           COALESCE(day.cm_per, 0), COALESCE(day.n, 0)
    FROM allc a
    LEFT JOIN night USING (city)
    LEFT JOIN spine USING (city)
    LEFT JOIN day USING (city)
    ORDER BY a.city
    """
    out = []
    for city, cm_sum, n_night, spine_c, day_cm, n_day in con().execute(
        sql, main_params + date_params + store_params
    ).fetchall():
        night_cm = (cm_sum or 0.0) - 2300.0 * (spine_c or 0)
        out.append({
            "city": city,
            "night_orders": int(n_night or 0) if band in ("all", "night") else 0,
            "night_cm_per_order": ((night_cm / n_night) if n_night else 0.0) if band in ("all", "night") else 0.0,
            "day_orders": int(n_day or 0) if band in ("all", "day") else 0,
            "day_cm_per_order": (float(day_cm or 0.0) if n_day else 0.0) if band in ("all", "day") else 0.0,
        })
    return out


@app.get("/api/margin/by-hour")
def margin_by_hour(cities: str = "", band: str = "all", groups: str = "",
                   week_min: Optional[int] = None, week_max: Optional[int] = None) -> list[dict[str, Any]]:
    clause, params = _where(_split(cities), band, _split(groups), week_min, week_max)
    df = con().execute(
        f"""SELECT hour, COUNT(*) AS orders, AVG(cm) AS cm_per_order, SUM(cm) AS cm_total
            FROM orders {clause} GROUP BY hour ORDER BY hour""",
        params,
    ).fetchdf()
    return _records(df)


@app.get("/api/stores")
def stores(cities: str = "", band: str = "all", groups: str = "",
           week_min: Optional[int] = None, week_max: Optional[int] = None) -> list[dict[str, Any]]:
    clause, params = _where(_split(cities), band, _split(groups), week_min, week_max)
    df = con().execute(
        f"""SELECT store_id, COUNT(*) AS orders, SUM(cm) AS cm_total, AVG(cm) AS cm_per_order
            FROM orders {clause} GROUP BY store_id ORDER BY orders DESC""",
        params,
    ).fetchdf()
    return _records(df)


@app.get("/api/experiment/results")
def experiment_results() -> list[dict[str, Any]]:
    return _csv_records(CLEAN / "experiment_results.csv")


@app.get("/api/experiment/novelty")
def experiment_novelty() -> list[dict[str, Any]]:
    return _csv_records(CLEAN / "experiment_novelty.csv")


@app.get("/api/experiment/balance")
def experiment_balance() -> list[dict[str, Any]]:
    return _csv_records(CLEAN / "experiment_balance_city.csv")


@app.get("/api/bonus/daytime")
def bonus_daytime() -> list[dict[str, Any]]:
    return _csv_records(CLEAN / "bonus_night_users_daytime.csv")


@app.get("/api/bonus/forecast")
def bonus_forecast() -> list[dict[str, Any]]:
    return _csv_records(CLEAN / "bonus_night_forecast.csv")


@app.get("/api/quality/audit")
def quality_audit() -> list[dict[str, Any]]:
    return _csv_records(QUAL / "data_quality_audit.csv")


@app.get("/api/questions")
def questions() -> list[dict[str, Any]]:
    out = []
    for r in _csv_records(CLEAN / "answers.csv"):
        try:
            answer = json.loads(r.get("answer") or "[]")
        except (TypeError, ValueError):
            answer = r.get("answer")
        out.append({"no": r.get("question_no"), "question": r.get("question"),
                    "sql": r.get("sql"), "answer": answer})
    return out


@app.get("/api/ask")
def ask(q: str = "") -> dict[str, Any]:
    ql = q.lower()
    c = con()
    sql = None
    if "refund" in ql:
        sql = f"""
        WITH g AS (SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END band, SUM(gmv) pos
                   FROM orders WHERE is_since_launch GROUP BY 1),
             r AS (SELECT CASE WHEN date_part('hour', created_at_ist) BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END band,
                          SUM(refund_gmv) ref
                   FROM read_parquet('{REFUNDS_PQ}') WHERE created_at_ist >= TIMESTAMP '2026-09-28' GROUP BY 1)
        SELECT g.band AS band, ROUND(100.0 * r.ref / g.pos, 2) AS refund_rate_pct
        FROM g JOIN r USING (band) ORDER BY band
        """
    elif "city" in ql:
        sql = ("SELECT city, ROUND(AVG(gmv), 2) AS average_order, ROUND(SUM(gmv), 2) AS sales "
               "FROM orders WHERE is_since_launch GROUP BY city ORDER BY sales DESC")
    elif "night" in ql and "share" in ql:
        sql = ("SELECT ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_share_pct "
               "FROM orders WHERE is_since_launch")
    if not sql:
        return {"columns": [], "rows": [], "hint": True}
    df = c.execute(sql).fetchdf()
    return {"columns": list(df.columns), "rows": _records(df), "hint": False}


FRONTEND_DIST = ROOT / "frontend" / "dist"
if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
