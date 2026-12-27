"""Load the existing project datasets into the MySQL account."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from mysql_db import ensure_database, mysql_engine


ROOT = Path(__file__).resolve().parent.parent


def sync_file(path: Path, table_name: str) -> int:
    frame = pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path)
    frame.to_sql(table_name, mysql_engine(), if_exists="replace", index=False)
    return len(frame)


def run() -> None:
    ensure_database()
    paths = [
        *(ROOT / "data" / "raw").glob("*.csv"),
        *(ROOT / "data" / "cleaned").glob("*.csv"),
        *(ROOT / "data" / "cleaned").glob("*.parquet"),
    ]
    for path in sorted(set(paths)):
        rows = sync_file(path, path.stem)
        print(f"{path.stem}: {rows:,} rows")


if __name__ == "__main__":
    run()
