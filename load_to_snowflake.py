"""
Load CSVs from data/ into Snowflake BRONZE schema.
Run this after scraper.py, then run `dbt run` to build the marts.

Usage:
    python load_to_snowflake.py
"""
import os
import pandas as pd
from dotenv import load_dotenv
import snowflake.connector
from snowflake.connector.pandas_tools import write_pandas

load_dotenv()

CONN_PARAMS = {
    "account":       os.environ["SNOWFLAKE_ACCOUNT"],
    "user":          os.environ["SNOWFLAKE_USER"],
    "password":      os.environ["SNOWFLAKE_PASSWORD"],
    "warehouse":     os.environ.get("SNOWFLAKE_WAREHOUSE", "COMPUTE_WH"),
    "database":      os.environ.get("SNOWFLAKE_DATABASE", "FOOTBALL"),
    "schema":        "BRONZE",
    "role":          os.environ.get("SNOWFLAKE_ROLE", "ACCOUNTADMIN"),
}

TABLES = {
    "bronze_fbref_player_stats":     "data/fbref_player_stats.csv",
    "bronze_fbref_schedule":         "data/fbref_schedule.csv",
    "bronze_fbref_match_stats":      "data/fbref_match_stats.csv",
    "bronze_fbref_lineup":           "data/fbref_lineup.csv",
    "bronze_fbref_events":           "data/fbref_events.csv",
    "bronze_scorito_market_points":  "data/scorito_market_points.csv",
    "bronze_scorito_players":        "data/scorito_players.csv",
    "bronze_scorito_teams":          "data/scorito_teams.csv",
    "bronze_match_results":          "data/football_data_matches.csv",
    "bronze_scorito_market_history": "data/scorito_market_history.csv",
    "bronze_scorito_market_prices":  "data/scorito_market_prices.csv",
}

def ensure_schema(cur):
    cur.execute("CREATE DATABASE IF NOT EXISTS FOOTBALL")
    cur.execute("USE DATABASE FOOTBALL")
    cur.execute("CREATE SCHEMA IF NOT EXISTS BRONZE")
    cur.execute("USE SCHEMA BRONZE")

def load_table(conn, cur, table_name, csv_path):
    if not os.path.exists(csv_path):
        print(f"  Skipping {table_name}: {csv_path} not found")
        return

    df = pd.read_csv(csv_path)
    df.columns = [c.upper() for c in df.columns]  # Snowflake uppercases identifiers

    cur.execute(f"DROP TABLE IF EXISTS {table_name.upper()}")
    success, nchunks, nrows, _ = write_pandas(conn, df, table_name.upper(), auto_create_table=True)
    print(f"  {table_name}: {nrows} rows loaded ({nchunks} chunks)")

def main():
    print("Connecting to Snowflake...")
    conn = snowflake.connector.connect(**CONN_PARAMS)
    cur = conn.cursor()

    ensure_schema(cur)

    for table_name, csv_path in TABLES.items():
        print(f"Loading {table_name}...")
        load_table(conn, cur, table_name, csv_path)

    cur.close()
    conn.close()
    print("\nDone. Run `dbt run` next to build staging + intermediate + marts.")

if __name__ == "__main__":
    main()
