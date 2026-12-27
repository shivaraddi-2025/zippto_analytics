"""MySQL connection helpers for the Zippto dashboard."""
from __future__ import annotations

import os
import re
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.engine import URL


ROOT = Path(__file__).resolve().parent.parent


def mysql_engine() -> Engine:
    password = os.environ.get("MYSQL_PASSWORD")
    if not password:
        raise RuntimeError("MYSQL_PASSWORD is not set")

    host = os.environ.get("MYSQL_HOST", "localhost")
    port = int(os.environ.get("MYSQL_PORT", "3306"))
    database = os.environ.get("MYSQL_DATABASE", "zippto_analytics")
    user = os.environ.get("MYSQL_USER", "root")
    url = URL.create(
        "mysql+pymysql",
        username=user,
        password=password,
        host=host,
        port=port,
        database=database,
    )
    return create_engine(url)


def ensure_database() -> None:
    """Create the selected database when the account has permission."""
    password = os.environ.get("MYSQL_PASSWORD")
    if not password:
        raise RuntimeError("MYSQL_PASSWORD is not set")

    host = os.environ.get("MYSQL_HOST", "localhost")
    port = int(os.environ.get("MYSQL_PORT", "3306"))
    database = os.environ.get("MYSQL_DATABASE", "zippto_analytics")
    if not re.fullmatch(r"[A-Za-z0-9_$-]+", database):
        raise RuntimeError("MYSQL_DATABASE contains unsupported characters")
    user = os.environ.get("MYSQL_USER", "root")
    url = URL.create(
        "mysql+pymysql",
        username=user,
        password=password,
        host=host,
        port=port,
    )
    engine = create_engine(url)
    with engine.connect() as connection:
        connection.execute(text("CREATE DATABASE IF NOT EXISTS `" + database.replace("`", "``") + "`"))


def read_table(table_name: str) -> pd.DataFrame:
    engine = mysql_engine()
    with engine.connect() as connection:
        exists = connection.execute(
            text(
                "SELECT COUNT(*) FROM information_schema.tables "
                "WHERE table_schema = :database AND table_name = :table"
            ),
            {"database": os.environ.get("MYSQL_DATABASE", "Zippto"), "table": table_name},
        ).scalar()
    if not exists:
        raise FileNotFoundError(f"MySQL table '{table_name}' was not found")
    return pd.read_sql_table(table_name, engine)
