"""Export the gold tables to site/data/spelers.json for the static player search page.
Read-only: the page needs no Snowflake credentials, the server only hosts the JSON."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import snowflake.connector
from dotenv import load_dotenv

load_dotenv()

OUT = Path(__file__).parent / "site" / "data" / "spelers.json"

QUERIES = {
    "seasons": """
        select f.player_id, d.player_name, d.club, f.competition, f.season, f.position,
               f.price, f.scorito_points, f.matches_played, f.minutes, f.goals, f.assists,
               f.points_per_million, f.minutes_per_million, f.points_per_90
        from gold.fct_player_season f
        join gold.dim_player d using (player_id)
        order by f.season desc, f.scorito_points desc
    """,
    "breakdown": """
        select b.player_id, d.player_name, d.club, b.competition, d.position,
               b.matches, b.minutes, b.pts_playing_time, b.pts_goals, b.pts_assists,
               b.pts_team_result, b.pts_clean_sheet, b.pts_goals_conceded, b.pts_cards,
               b.pts_penalties, b.pts_own_goals, b.pts_total, b.scorito_points,
               b.reconciliation_status
        from gold.agg_player_points_breakdown b
        join gold.dim_player d using (player_id)
        order by b.scorito_points desc
    """,
}


def to_json_value(v):
    if v is None:
        return None
    if isinstance(v, (int, str, bool)):
        return v
    return float(v)  # Decimal


def main():
    conn = snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        warehouse=os.environ.get("SNOWFLAKE_WAREHOUSE", "COMPUTE_WH"),
        database="FOOTBALL",
        schema="RAW_GOLD",
        role=os.environ.get("SNOWFLAKE_ROLE", "ACCOUNTADMIN"),
    )
    cur = conn.cursor()
    cur.execute("use schema FOOTBALL.RAW_GOLD")
    out = {"exported_at": datetime.now(timezone.utc).isoformat(timespec="minutes")}
    for name, sql in QUERIES.items():
        cur.execute(sql.replace("gold.", ""))
        cols = [c[0].lower() for c in cur.description]
        out[name] = {"columns": cols, "rows": [[to_json_value(v) for v in r] for r in cur.fetchall()]}
        print(f"{name}: {len(out[name]['rows'])} rows")
    conn.close()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {OUT} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
