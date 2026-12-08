"""
Load CSV files into the football PostgreSQL database.

Usage:
    python load_csvs.py
"""

import io
import os
from pathlib import Path

import pandas as pd
import psycopg2
from dotenv import load_dotenv

load_dotenv()

DB_HOST     = os.getenv("DB_HOST", "localhost")
DB_PORT     = int(os.getenv("DB_PORT", "5432"))
DB_NAME     = os.getenv("DB_NAME", "football")
APP_USER    = os.getenv("DB_USER", "football_app")
APP_PASSWORD = os.getenv("DB_PASSWORD", "")
DATA_DIR    = Path("data")

FILES = [
    (DATA_DIR / "player_match_stats.csv", "player_match_stats", "player"),
    (DATA_DIR / "squads.csv",             "squads",             "player"),
    (DATA_DIR / "scorito_prices.csv",     "scorito_prices",     None),
]

conn = psycopg2.connect(host=DB_HOST, port=DB_PORT, dbname=DB_NAME,
                        user=APP_USER, password=APP_PASSWORD)
cur = conn.cursor()

for path, table, required_col in FILES:
    if not path.exists():
        print(f"  {path.name} not found — skipping")
        continue

    df = pd.read_csv(path, dtype=str).where(pd.notnull(pd.read_csv(path, dtype=str)), None)
    if required_col and required_col in df.columns:
        before = len(df)
        df = df[df[required_col].notna()]
        dropped = before - len(df)
        if dropped:
            print(f"  Dropped {dropped} rows with null {required_col}")

    cols = ", ".join(df.columns)
    buf = io.StringIO()
    df.to_csv(buf, index=False, header=False, na_rep="")
    buf.seek(0)
    cur.copy_expert(f"COPY {table} ({cols}) FROM STDIN WITH (FORMAT csv, NULL '')", buf)
    conn.commit()
    print(f"  Loaded {len(df):,} rows -> {table}")

cur.close()
conn.close()
print("\nDone!")
