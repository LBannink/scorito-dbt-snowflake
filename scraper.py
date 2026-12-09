#!/usr/bin/env python3
"""
Scraper for FootballProject bronze layer.

Outputs (data/):
  fbref_player_stats.csv        — FBref season stats, Eredivisie + KKD
  scorito_market_points.csv     — Scorito points per player this season
  scorito_players.csv           — Scorito player registry (name, team, position)
  scorito_teams.csv             — Scorito team registry

Usage:
    python scraper.py
"""

import logging
import os
import time
import unicodedata
import re
from pathlib import Path

import pandas as pd
import requests
import cloudscraper
import soccerdata as sd
from dotenv import load_dotenv

load_dotenv()

scraper_session = cloudscraper.create_scraper()

# ── Configuration ─────────────────────────────────────────────────────────────

LEAGUES = ["NED-Eredivisie", "NED-Eerste Divisie"]
SEASONS = ["2021-2022", "2022-2023", "2023-2024", "2024-2025", "2025-2026", "2026-2027"]

# Scorito competition config — market_id for points, event_id for player/team lists
SCORITO_COMPETITIONS = [
    {"name": "eredivisie",    "market_id": 312, "event_id": 806},
    {"name": "eerste-divisie","market_id": 313, "event_id": 807},
]

# All 5-season historical markets (both competitions) for comprehensive history scrape
SCORITO_HISTORICAL_MARKETS = [
    {"competition": "eredivisie",     "market_id": 312, "season": "2026-2027"},
    {"competition": "eredivisie",     "market_id": 291, "season": "2025-2026"},
    {"competition": "eredivisie",     "market_id": 271, "season": "2024-2025"},
    {"competition": "eredivisie",     "market_id": 245, "season": "2023-2024"},
    {"competition": "eredivisie",     "market_id": 210, "season": "2022-2023"},
    {"competition": "eerste-divisie", "market_id": 313, "season": "2026-2027"},
    {"competition": "eerste-divisie", "market_id": 290, "season": "2025-2026"},
    {"competition": "eerste-divisie", "market_id": 273, "season": "2024-2025"},
    {"competition": "eerste-divisie", "market_id": 247, "season": "2023-2024"},
    {"competition": "eerste-divisie", "market_id": 212, "season": "2022-2023"},
]

SCORITO_MARKET_POINTS_URL = "https://footballmanager-query.scorito.com/v1.0/marketplayerpoints/{market_id}"
SCORITO_MARKET_PRICES_URL = "https://footballmanager-query.scorito.com/v1.0/teamplayerenriched/market/{market_id}"
SCORITO_PLAYERS_URL       ="https://sports-football.scorito.com/v1/teamplayer/event/{event_id}"
SCORITO_TEAMS_URL         = "https://sports-football.scorito.com/v1/teams/event/{event_id}"

# football-data.org
FOOTBALL_DATA_BASE   = "https://api.football-data.org/v4"
FOOTBALL_DATA_SEASONS = [2021, 2022, 2023, 2024, 2025, 2026, 2027]  # season start years

OUTPUT_DIR = Path("data")

# ── Logging ───────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# ── Helpers ───────────────────────────────────────────────────────────────────

def clean_name(name: str) -> str:
    if not isinstance(name, str):
        return ""
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("utf-8")
    name = re.sub(r"[^A-Za-z0-9]+", "", name)
    return name.lower()


def scorito_get(url: str) -> list:
    resp = scraper_session.get(url, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    return data if isinstance(data, list) else data.get("Content", [])


CURRENT_SEASON = "2026-2027"

# ── FBref ─────────────────────────────────────────────────────────────────────

def scrape_fbref() -> pd.DataFrame:
    log.info("Fetching FBref stats for %s", LEAGUES)
    # Let soccerdata use its native Chrome driver (seleniumbase) for fresh requests.
    # Cloudscraper override previously blocked this for uncached seasons.
    fbref = sd.FBref(leagues=LEAGUES, seasons=SEASONS)
    df = fbref.read_player_season_stats(stat_type="standard")

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.droplevel(0)
    df = df.reset_index()
    # Drop duplicate columns that arise from multiple FBref stat groups
    df = df.loc[:, ~df.columns.duplicated()]

    rename = {
        "league": "competition", "season": "season", "team": "team",
        "player": "player", "MP": "matches_played", "Min": "minutes",
        "Gls": "goals", "Ast": "assists", "Sh": "shots",
        "SoT": "shots_on_target", "CrdY": "yellow_cards", "CrdR": "red_cards",
        "xG": "xg", "xAG": "xag",
    }
    keep = [c for c in rename if c in df.columns]
    df = df[keep].rename(columns={c: rename[c] for c in keep})
    df["cleaned_name"] = df["player"].apply(clean_name)

    def _expand_season(s):
        s = str(s)
        if len(s) == 4 and s.isdigit():
            return f"20{s[:2]}-20{s[2:]}"
        return s

    df["season"] = df["season"].apply(_expand_season)
    log.info("  %d rows", len(df))
    return df


def scrape_fbref_schedule() -> pd.DataFrame:
    """Match schedule + results for the current season (home/away teams, score)."""
    log.info("Fetching FBref schedule — %s, season %s", LEAGUES, CURRENT_SEASON)
    fbref = sd.FBref(leagues=LEAGUES, seasons=[CURRENT_SEASON])
    df = fbref.read_schedule()

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = ["_".join(str(c) for c in col).strip("_") for col in df.columns]
    df = df.reset_index()
    df = df.loc[:, ~df.columns.duplicated()]

    keep = ["game", "league", "season", "week", "date", "home_team", "away_team", "score"]
    df = df[[c for c in keep if c in df.columns]].rename(columns={
        "game": "game_id", "league": "competition", "week": "round",
    })

    # Split "2-1" score into home_score / away_score for played matches
    played = df["score"].notna() & df["score"].str.contains("–|-", regex=True)
    df[["home_score", "away_score"]] = None, None
    if played.any():
        split = df.loc[played, "score"].str.split(r"[–-]", expand=True)
        df.loc[played, "home_score"] = pd.to_numeric(split[0].str.strip(), errors="coerce")
        df.loc[played, "away_score"] = pd.to_numeric(split[1].str.strip(), errors="coerce")

    df = df.drop(columns=["score"])
    log.info("  %d rows (%d played)", len(df), played.sum())
    return df


def scrape_fbref_lineup() -> pd.DataFrame:
    """Per-match lineup with is_starter flag for the current season only."""
    log.info("Fetching FBref lineup — %s, season %s", LEAGUES, CURRENT_SEASON)
    fbref = sd.FBref(leagues=LEAGUES, seasons=[CURRENT_SEASON])
    df = fbref.read_lineup().reset_index()
    rename = {
        "league": "competition", "season": "season", "game": "match_id",
        "player": "player", "team": "team", "is_starter": "is_starter",
        "position": "position", "minutes_played": "minutes",
    }
    keep = [c for c in rename if c in df.columns]
    df = df[keep].rename(columns={c: rename[c] for c in keep})
    df["cleaned_name"] = df["player"].apply(clean_name)
    log.info("  %d rows", len(df))
    return df


def scrape_fbref_events() -> pd.DataFrame:
    """Per-match events (goals, own goals, cards, subs) for the current season only.
    The summary match stats have no own-goal column for these leagues; events do."""
    log.info("Fetching FBref events — %s, season %s", LEAGUES, CURRENT_SEASON)
    fbref = sd.FBref(leagues=LEAGUES, seasons=[CURRENT_SEASON])
    df = fbref.read_events().reset_index()
    rename = {
        "league": "competition", "season": "season", "game": "match_id",
        "team": "team", "minute": "minute", "player1": "player",
        "player2": "player2", "event_type": "event_type",
    }
    keep = [c for c in rename if c in df.columns]
    df = df[keep].rename(columns={c: rename[c] for c in keep})
    df["minute"] = df["minute"].astype(str).str.replace(r"[^0-9+]", "", regex=True)
    df["cleaned_name"] = df["player"].fillna("").apply(clean_name)
    log.info("  %d rows", len(df))
    return df


def scrape_fbref_match_stats() -> pd.DataFrame:
    """Per-match player stats (goals, assists, minutes) for the current season only."""
    log.info("Fetching FBref per-match stats — %s, season %s", LEAGUES, CURRENT_SEASON)
    fbref = sd.FBref(leagues=LEAGUES, seasons=[CURRENT_SEASON])
    df = fbref.read_player_match_stats(stat_type="summary")

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = ["_".join(str(c) for c in col).strip("_") for col in df.columns]
    df = df.reset_index()
    df = df.loc[:, ~df.columns.duplicated()]

    rename = {
        "league": "competition", "season": "season", "team": "team",
        "player": "player", "game": "match_id", "date": "match_date",
        "round": "round", "venue": "venue", "pos": "position",
        # flat columns (older soccerdata versions)
        "Min": "minutes", "min": "minutes",
        "Gls": "goals", "Ast": "assists",
        "PK": "penalties_scored", "PKatt": "penalties_attempted",
        "CrdY": "yellow_cards", "CrdR": "red_cards",
        "xG": "xg", "xAG": "xag",
        # prefixed columns (MultiIndex flattened)
        "Performance_Gls": "goals", "Performance_Ast": "assists",
        "Performance_PK": "penalties_scored", "Performance_PKatt": "penalties_attempted",
        "Performance_CrdY": "yellow_cards", "Performance_CrdR": "red_cards",
        "Performance_xG": "xg", "Performance_xAG": "xag",
    }
    keep = [c for c in rename if c in df.columns]
    df = df[keep].rename(columns={c: rename[c] for c in keep})
    df["cleaned_name"] = df["player"].apply(clean_name)
    log.info("  %d rows", len(df))
    return df


# ── Scorito ───────────────────────────────────────────────────────────────────

def scrape_scorito_market_points() -> pd.DataFrame:
    frames = []
    for comp in SCORITO_COMPETITIONS:
        log.info("Fetching Scorito points — %s (market_id=%d)", comp["name"], comp["market_id"])
        rows = scorito_get(SCORITO_MARKET_POINTS_URL.format(market_id=comp["market_id"]))
        df = pd.DataFrame(rows)
        df["competition"] = comp["name"]
        frames.append(df)
        log.info("  %d rows", len(df))
    return pd.concat(frames, ignore_index=True)


def scrape_scorito_players() -> pd.DataFrame:
    frames = []
    for comp in SCORITO_COMPETITIONS:
        log.info("Fetching Scorito players — %s (event_id=%d)", comp["name"], comp["event_id"])
        rows = scorito_get(SCORITO_PLAYERS_URL.format(event_id=comp["event_id"]))
        df = pd.DataFrame(rows)
        df["competition"] = comp["name"]
        df["cleaned_name"] = (df["FirstName"].fillna("") + " " + df["LastName"].fillna("")).str.strip().apply(clean_name)
        frames.append(df)
        log.info("  %d rows", len(df))
    return pd.concat(frames, ignore_index=True)


def scrape_scorito_teams() -> pd.DataFrame:
    frames = []
    for comp in SCORITO_COMPETITIONS:
        log.info("Fetching Scorito teams — %s (event_id=%d)", comp["name"], comp["event_id"])
        rows = scorito_get(SCORITO_TEAMS_URL.format(event_id=comp["event_id"]))
        df = pd.DataFrame(rows)
        df["competition"] = comp["name"]
        frames.append(df)
        log.info("  %d rows", len(df))
    return pd.concat(frames, ignore_index=True)


# ── Scorito market history ────────────────────────────────────────────────────

def scrape_scorito_market_history() -> pd.DataFrame:
    """Fetch all players + points for each historical market (5 seasons, both competitions).

    Uses the market endpoint rather than per-player calls so we capture players who left
    the competition in earlier seasons (no survivorship bias).
    """
    frames = []
    for m in SCORITO_HISTORICAL_MARKETS:
        log.info(
            "Fetching Scorito market history — %s %s (market_id=%d)",
            m["competition"], m["season"], m["market_id"],
        )
        rows = scorito_get(SCORITO_MARKET_POINTS_URL.format(market_id=m["market_id"]))
        if rows:
            df = pd.DataFrame(rows)
            df["competition"] = m["competition"]
            df["season"] = m["season"]
            frames.append(df)
            log.info("  %d rows", len(df))
        else:
            log.warning("  0 rows — market_id=%d may be wrong", m["market_id"])

    result = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    log.info("Total market history rows: %d", len(result))
    return result


# ── football-data.org ─────────────────────────────────────────────────────────

def scrape_football_data_matches() -> pd.DataFrame:
    api_key = os.environ.get("FOOTBALL_DATA_API_KEY", "")
    headers = {"X-Auth-Token": api_key}
    frames = []

    for season in FOOTBALL_DATA_SEASONS:
        log.info("Fetching football-data.org matches — Eredivisie %d", season)
        url = f"{FOOTBALL_DATA_BASE}/competitions/DED/matches?season={season}"
        resp = requests.get(url, headers=headers, timeout=15)
        if resp.status_code != 200:
            log.warning("  %s — skipping", resp.status_code)
            continue

        matches = resp.json().get("matches", [])
        rows = []
        for m in matches:
            rows.append({
                "match_id":        m["id"],
                "season":          f"{season}-{season+1}",
                "matchday":        m.get("matchday"),
                "status":          m.get("status"),
                "date":            m.get("utcDate", "")[:10],
                "home_team":       m["homeTeam"]["name"],
                "away_team":       m["awayTeam"]["name"],
                "home_team_id":    m["homeTeam"]["id"],
                "away_team_id":    m["awayTeam"]["id"],
                "home_score":      (m.get("score", {}).get("fullTime") or {}).get("home"),
                "away_score":      (m.get("score", {}).get("fullTime") or {}).get("away"),
                "winner":          (m.get("score", {}).get("winner")),
            })
        df = pd.DataFrame(rows)
        frames.append(df)
        log.info("  %d matches", len(df))

    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


# ── Entry point ───────────────────────────────────────────────────────────────

def scrape_scorito_market_prices() -> pd.DataFrame:
    """Price history per player per market. One row per price period (startDateTime..endDateTime);
    the open row (no endDateTime) is the current price. Scorito only serves this from 2024-2025 on."""
    frames = []
    for m in SCORITO_HISTORICAL_MARKETS:
        rows = scorito_get(SCORITO_MARKET_PRICES_URL.format(market_id=m["market_id"]))
        log.info("Fetching Scorito prices — %s %s (market_id=%d): %d rows",
                 m["competition"], m["season"], m["market_id"], len(rows))
        if rows:
            df = pd.DataFrame(rows)
            df["competition"] = m["competition"]
            df["season"] = m["season"]
            frames.append(df)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def main():
    OUTPUT_DIR.mkdir(exist_ok=True)

    saves = [
        ("fbref_player_stats.csv",        scrape_fbref),
        ("fbref_schedule.csv",            scrape_fbref_schedule),
        ("fbref_match_stats.csv",         scrape_fbref_match_stats),
        ("fbref_lineup.csv",              scrape_fbref_lineup),
        ("fbref_events.csv",              scrape_fbref_events),
        ("scorito_market_points.csv",     scrape_scorito_market_points),
        ("scorito_players.csv",           scrape_scorito_players),
        ("scorito_teams.csv",             scrape_scorito_teams),
        ("football_data_matches.csv",     scrape_football_data_matches),
        ("scorito_market_history.csv",    scrape_scorito_market_history),
        ("scorito_market_prices.csv",     scrape_scorito_market_prices),
    ]

    for filename, fn in saves:
        df = fn()
        path = OUTPUT_DIR / filename
        df.to_csv(path, index=False)
        log.info("Saved %s (%d rows)", path, len(df))

    log.info("Done.")


if __name__ == "__main__":
    main()
