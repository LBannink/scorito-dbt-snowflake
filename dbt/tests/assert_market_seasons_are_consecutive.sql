-- Each Scorito market must share a reasonable part of its players with the previous season in the
-- same competition. A market with almost no overlap is a different game mapped to the wrong season
-- (market 293 was once mapped to eerste-divisie 2025-2026 and shared 5 players with its neighbours).
with players as (
    select distinct competition, season, player_id
    from {{ ref('silver_scorito_history') }}
),
seasons as (
    select competition, season, count(*) as players,
           lag(season) over (partition by competition order by season) as previous_season
    from players
    group by competition, season
)
select s.competition, s.season, s.players, count(prev.player_id) as shared_with_previous
from seasons s
join players cur  on cur.competition = s.competition and cur.season = s.season
left join players prev
    on prev.competition = s.competition and prev.season = s.previous_season and prev.player_id = cur.player_id
where s.previous_season is not null
group by s.competition, s.season, s.players
having count(prev.player_id) < 0.2 * s.players
