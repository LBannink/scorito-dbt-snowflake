"""
Data layer — loads football match stats and exposes a clean query API.
"""

from __future__ import annotations

import io
import os
from pathlib import Path

import pandas as pd
import psycopg2
import requests
from dotenv import load_dotenv

load_dotenv()

STATS_PATH   = Path("data/player_match_stats.csv")
SQUADS_PATH  = Path("data/squads.csv")

DB_SETTINGS = {
    "host":     os.getenv("DB_HOST",     "localhost"),
    "port":     int(os.getenv("DB_PORT", "5432")),
    "dbname":   os.getenv("DB_NAME",     "football"),
    "user":     os.getenv("DB_USER",     "football_app"),
    "password": os.getenv("DB_PASSWORD", ""),
}

SCORITO_URL = "https://cycling.scorito.com/voetbalmanager/v2.0/marketplayer/TODO"  # update with real endpoint

COMPETITIONS = {
    "eredivisie":          "Eredivisie",
    "keuken-kampioen-div": "Keuken Kampioen Divisie",
}


def _get_db_conn():
    return psycopg2.connect(**DB_SETTINGS)


def load() -> pd.DataFrame:
    """Load player match stats from DB (falls back to CSV)."""
    _cols = ["competition", "season", "date", "round", "home_team", "away_team",
             "player", "team", "position", "minutes",
             "goals", "assists", "shots", "shots_on_target",
             "yellow_cards", "red_cards", "xg", "xag"]
    try:
        conn = _get_db_conn()
        df = pd.read_sql(f"SELECT {', '.join(_cols)} FROM player_match_stats", conn)
        conn.close()
    except Exception:
        if not STATS_PATH.exists():
            return pd.DataFrame(columns=_cols)
        df = pd.read_csv(STATS_PATH)

    df["goals"]   = pd.to_numeric(df["goals"],   errors="coerce").fillna(0).astype(int)
    df["assists"] = pd.to_numeric(df["assists"], errors="coerce").fillna(0).astype(int)
    df["xg"]      = pd.to_numeric(df["xg"],      errors="coerce")
    df["player_search"] = df["player"].str.lower().str.strip()
    return df


def search_players(df: pd.DataFrame, query: str) -> list[str]:
    q = query.strip().lower()
    if not q:
        return []
    return sorted(df.loc[df["player_search"].str.contains(q, na=False), "player"].unique().tolist())


def player_stats(df: pd.DataFrame, player: str) -> pd.DataFrame:
    return df[df["player"] == player].drop(columns=["player_search"], errors="ignore")


def load_squads() -> pd.DataFrame:
    _cols = ["competition", "season", "team", "player", "position"]
    try:
        conn = _get_db_conn()
        df = pd.read_sql(f"SELECT {', '.join(_cols)} FROM squads", conn)
        conn.close()
        return df
    except Exception:
        if not SQUADS_PATH.exists():
            return pd.DataFrame(columns=_cols)
        return pd.read_csv(SQUADS_PATH, dtype=str)


def load_scorito() -> pd.DataFrame:
    """Load player prices from DB. Falls back to live API if table is empty."""
    try:
        conn = _get_db_conn()
        df = pd.read_sql("SELECT player, price, team, position FROM scorito_prices", conn)
        conn.close()
        if not df.empty:
            return df
    except Exception:
        pass
    return sync_scorito_to_db()


def sync_scorito_to_db() -> pd.DataFrame:
    """Fetch prices from Scorito API and store in DB."""
    resp = requests.get(SCORITO_URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
    resp.raise_for_status()
    # TODO: parse response once real endpoint is confirmed
    players = resp.json()["Content"]
    rows = [{"player": f"{p['FirstName']} {p['LastName']}", "price": p["Price"],
             "team": p.get("TeamName", ""), "position": p.get("Position", "")} for p in players]
    df = pd.DataFrame(rows)

    conn = _get_db_conn()
    cur = conn.cursor()
    cur.execute("TRUNCATE TABLE scorito_prices")
    buf = io.StringIO()
    df.to_csv(buf, index=False, header=False)
    buf.seek(0)
    cur.copy_expert("COPY scorito_prices (player, price, team, position) FROM STDIN WITH (FORMAT csv, NULL '')", buf)
    conn.commit()
    cur.close()
    conn.close()
    return df


# ── Scorito points ────────────────────────────────────────────────────────────

# Placeholder — to be updated from the actual Scorito football rules
GOAL_PTS      = {"forward": 6, "midfielder": 8, "defender": 10, "goalkeeper": 12}
ASSIST_PTS    = 4
CLEAN_SHEET   = {"goalkeeper": 6, "defender": 4}
YELLOW_PTS    = -1
RED_PTS       = -3
PER_90_BONUS  = 2   # for playing 60+ minutes


def calc_scorito_points(df: pd.DataFrame, player: str) -> pd.DataFrame:
    """
    Calculate estimated Scorito points per match for a player.
    Uses a placeholder point system — update from real Scorito football rules.
    """
    pdata = player_stats(df, player).copy()
    if pdata.empty:
        return pd.DataFrame()

    pos = pdata["position"].mode()[0].lower() if not pdata["position"].empty else "midfielder"
    gpts = GOAL_PTS.get(pos, 6)

    pdata["scorito_pts"] = (
        pdata["goals"] * gpts
        + pdata["assists"] * ASSIST_PTS
        + pdata["yellow_cards"] * YELLOW_PTS
        + pdata["red_cards"] * RED_PTS
        + (pdata["minutes"] >= 60).astype(int) * PER_90_BONUS
    )
    return pdata[["season", "date", "home_team", "away_team", "team",
                  "goals", "assists", "minutes", "scorito_pts"]]


def load_team(username: str) -> list[str]:
    try:
        conn = _get_db_conn()
        df = pd.read_sql("SELECT player FROM user_teams WHERE username = %s ORDER BY added_at",
                         conn, params=(username,))
        conn.close()
        return df["player"].tolist()
    except Exception:
        return []


def save_team(username: str, players: list[str]) -> None:
    conn = _get_db_conn()
    cur = conn.cursor()
    cur.execute("DELETE FROM user_teams WHERE username = %s", (username,))
    for player in players:
        cur.execute("INSERT INTO user_teams (username, player) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                    (username, player))
    conn.commit()
    cur.close()
    conn.close()
