"""
STEP 2 - Run every SQL query in sql/business_questions.sql against the clean
database and save each answer as a CSV file in outputs/sql_results/.
Run:  python step2_run_sql.py
"""
import re
import sqlite3
from pathlib import Path

import pandas as pd

BASE = Path(__file__).parent
OUT = BASE / "outputs" / "sql_results"
OUT.mkdir(parents=True, exist_ok=True)

sql_text = (BASE / "sql" / "business_questions.sql").read_text(encoding="utf-8")
# split the file on the "-- name: xxx" markers
parts = re.split(r"^-- name:\s*(\w+)\s*$", sql_text, flags=re.M)
queries = dict(zip(parts[1::2], parts[2::2]))

pd.set_option("display.width", 160)
pd.set_option("display.max_columns", 20)
with sqlite3.connect(BASE / "data" / "ecommerce.db") as con:
    for name, query in queries.items():
        df = pd.read_sql_query(query, con)
        df.to_csv(OUT / f"{name}.csv", index=False)
        print(f"\n### {name}  ({len(df)} rows)")
        print(df.head(12).to_string(index=False))
