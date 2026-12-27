"""M3 runner - executes answer_questions.sql via DuckDB and writes data/cleaned/answers.csv."""
from __future__ import annotations

import re
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "cleaned"

QUESTIONS = {
    1: "How many delivered orders are there after cleaning (all 16 weeks)?",
    2: "What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.",
    3: "What share of orders since launch are night orders (%)?",
    4: "What is the average order value (GMV) of night orders and of day orders since launch?",
    5: "What is the on-time % (delivered within the promised minutes) for night and day orders since launch?",
    6: "What is the contribution margin per order for night and day orders since launch?",
    7: "Which city has the most negative contribution margin per night order?",
    8: "What is the night repeat rate (% of night buyers with 2 or more night orders)?",
    9: "What is the refund rate (refunded GMV as % of GMV) for night and day orders since launch?",
    10: "How many duplicate order rows did you remove?",
    11: "How many raw rows have timestamps stamped in UTC?",
    12: "Night orders per assigned user (free-delivery vs control) and the % lift.",
}


def parse_blocks(sql_text: str):
    parts = re.split(r"--\s*===\s*Q(\d+)\s*===", sql_text)
    blocks = []
    for i in range(1, len(parts), 2):
        body = parts[i + 1]
        # drop the remainder of the marker line (human-readable question text)
        body = body.split("\n", 1)[1] if "\n" in body else ""
        blocks.append((int(parts[i]), body.strip()))
    return blocks


def run():
    con = duckdb.connect()
    con.execute(f"SET file_search_path='{ROOT.as_posix()}'")
    sql_text = (ROOT / "src" / "answer_questions.sql").read_text(encoding="utf-8")
    rows = []
    for qno, sql in parse_blocks(sql_text):
        res = con.execute(sql).fetchdf()
        rows.append({"question_no": qno, "question": QUESTIONS[qno],
                     "sql": " ".join(sql.split()),
                     "answer": res.to_json(orient="records", double_precision=2)})
        print(f"Q{qno}: {res.to_dict(orient='records')}")
    pd.DataFrame(rows).to_csv(CLEAN / "answers.csv", index=False)
    return rows


if __name__ == "__main__":
    run()
