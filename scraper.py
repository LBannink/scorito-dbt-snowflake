#!/usr/bin/env python3
"""
FBref Eredivisie / Keuken Kampioen Divisie scraper.

Scrapes player match stats per season.
Output: data/player_match_stats.csv

Resume-safe: already-scraped (competition, season) pairs are skipped on restart.
"""

import csv
import logging
import time
from pathlib import Path

import cloudscraper
from bs4 import BeautifulSoup
import pandas as pd

# ── Configuration ─────────────────────────────────────────────────────────────

BASE_URL = "https://fbref.com"

COMPETITIONS = {
    "eredivisie":          23,   # FBref competition ID
    "keuken-kampioen-div": 36,
}

START_SEASON = "2021-2022"
END_SEASON   = "2024-2025"

SEASONS = [
    "2021-2022",
    "2022-2023",
    "2023-2024",
    "2024-2025",
]

REQUEST_DELAY = 4.0   # FBref rate-limits aggressively — be generous

OUTPUT_FILE = Path("data/player_match_stats.csv")

CSV_COLUMNS = [
    "competition", "season", "date", "round", "home_team", "away_team",
    "player", "team", "position", "minutes",
    "goals", "assists", "shots", "shots_on_target",
    "yellow_cards", "red_cards", "xg", "xag",
]

# ── Logging ───────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# ── HTTP ──────────────────────────────────────────────────────────────────────

session = cloudscraper.create_scraper()


def fetch(url: str) -> BeautifulSoup | None:
    try:
        resp = session.get(url, timeout=20)
        time.sleep(REQUEST_DELAY)
        if resp.status_code == 404:
            log.debug("404: %s", url)
            return None
        if resp.status_code == 429:
            log.warning("Rate limited — sleeping 60s")
            time.sleep(60)
            return fetch(url)
        resp.raise_for_status()
        return BeautifulSoup(resp.text, "html.parser")
    except Exception as exc:
        log.error("Request failed for %s: %s", url, exc)
        return None


# ── Parsing ───────────────────────────────────────────────────────────────────

def get_fixtures(comp_id: int, comp_slug: str, season: str) -> list[dict]:
    """Return list of match dicts for a competition/season."""
    url = f"{BASE_URL}/en/comps/{comp_id}/{season}/schedule/{season}-{comp_slug.replace('-',' ').title().replace(' ','-')}-Scores-and-Fixtures"
    soup = fetch(url)
    if soup is None:
        return []

    table = soup.find("table", id=lambda i: i and "sched_" in i)
    if table is None:
        log.warning("No fixtures table at %s", url)
        return []

    matches = []
    for row in table.find_all("tr"):
        cells = {th.get("data-stat"): th.get_text(strip=True) for th in row.find_all(["td", "th"])}
        if not cells.get("date") or not cells.get("home_team"):
            continue
        # Find match report link
        report_td = row.find("td", {"data-stat": "match_report"})
        report_link = report_td.find("a")["href"] if report_td and report_td.find("a") else None
        if not report_link:
            continue
        matches.append({
            "date":       cells.get("date", ""),
            "round":      cells.get("round", ""),
            "home_team":  cells.get("home_team", ""),
            "away_team":  cells.get("away_team", ""),
            "report_url": report_link,
        })
    return matches


def get_match_player_stats(match: dict, competition: str, season: str) -> list[dict]:
    """Scrape player stats from a single match report page."""
    soup = fetch(BASE_URL + match["report_url"])
    if soup is None:
        return []

    rows = []
    # FBref match pages have player stats tables for home and away (id: stats_{team_id}_summary)
    for stats_table in soup.find_all("table", id=lambda i: i and "stats_" in str(i) and "_summary" in str(i)):
        team_header = stats_table.find_previous("h2")
        team_name = team_header.get_text(strip=True) if team_header else ""

        for tr in stats_table.find_all("tr"):
            cells = {td.get("data-stat"): td.get_text(strip=True) for td in tr.find_all("td")}
            player_a = tr.find("th", {"data-stat": "player"})
            if player_a is None:
                continue
            player = player_a.get_text(strip=True)
            if not player or player.lower() == "player":
                continue

            def _int(key):
                v = cells.get(key, "")
                try:
                    return int(v) if v else 0
                except ValueError:
                    return 0

            def _float(key):
                v = cells.get(key, "")
                try:
                    return float(v) if v else 0.0
                except ValueError:
                    return 0.0

            rows.append({
                "competition":      competition,
                "season":           season,
                "date":             match["date"],
                "round":            match["round"],
                "home_team":        match["home_team"],
                "away_team":        match["away_team"],
                "player":           player,
                "team":             team_name,
                "position":         cells.get("position", ""),
                "minutes":          _int("minutes"),
                "goals":            _int("goals"),
                "assists":          _int("assists"),
                "shots":            _int("shots"),
                "shots_on_target":  _int("shots_on_target"),
                "yellow_cards":     _int("cards_yellow"),
                "red_cards":        _int("cards_red"),
                "xg":               _float("xg"),
                "xag":              _float("xag"),
            })
    return rows


# ── Resume helper ─────────────────────────────────────────────────────────────

def already_scraped() -> set[tuple[str, str]]:
    done = set()
    if OUTPUT_FILE.exists():
        with OUTPUT_FILE.open(encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    done.add((row["competition"], row["season"]))
                except KeyError:
                    pass
        if done:
            log.info("Resuming — %d (competition, season) pair(s) already done", len(done))
    return done


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    OUTPUT_FILE.parent.mkdir(exist_ok=True)
    done = already_scraped()
    file_exists = OUTPUT_FILE.exists() and OUTPUT_FILE.stat().st_size > 0

    with OUTPUT_FILE.open("a" if file_exists else "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        if not file_exists:
            writer.writeheader()

        for comp_slug, comp_id in COMPETITIONS.items():
            for season in SEASONS:
                if (comp_slug, season) in done:
                    log.info("Skipping %s %s (already scraped)", comp_slug, season)
                    continue

                log.info("=== %s %s ===", comp_slug.upper(), season)
                fixtures = get_fixtures(comp_id, comp_slug, season)
                log.info("  %d fixtures found", len(fixtures))

                for match in fixtures:
                    log.info("  %s  %s vs %s", match["date"], match["home_team"], match["away_team"])
                    stats = get_match_player_stats(match, comp_slug, season)
                    if stats:
                        writer.writerows(stats)
                        f.flush()
                        log.info("    %d player rows written", len(stats))
                    else:
                        log.warning("    No stats found")

    log.info("Done. Output: %s", OUTPUT_FILE.resolve())


if __name__ == "__main__":
    main()
