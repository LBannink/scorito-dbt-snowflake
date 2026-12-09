-- A finished FBref season must hold (almost) every minute played: teams × rounds × 11 players × 90 min.
-- Catches a season page that was cached mid-season (Eredivisie 2024-2025 was once cached in February
-- and stopped after round 21, which made every per-90 and per-million metric wrong for that season).
with seasons as (
    select competition, season, count(distinct team) as teams, sum(minutes) as minutes
    from {{ ref('silver_fbref_stats') }}
    where season < '2026-2027'
    group by competition, season
)
select competition, season, teams, minutes,
       teams * (teams - 1) * 2 * 11 * 90 as expected_minutes
from seasons
where minutes < 0.97 * teams * (teams - 1) * 2 * 11 * 90
