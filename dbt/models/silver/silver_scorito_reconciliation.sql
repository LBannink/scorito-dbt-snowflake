-- Reconciles our reconstructed Scorito points against Scorito's official season totals.
-- One row per Scorito player per competition for the current season.
-- status: exact | explained (diff documented in known_discrepancies) | unexplained | not_estimated

with estimated as (
    select
        scorito_player_id,
        competition,
        max_by(cleaned_name, match_id)  as cleaned_name,
        max_by(team, match_id)          as team,
        count(*)                        as games,
        sum(pts_total_estimated)        as estimated_points
    from {{ ref('silver_scorito_points_per_game') }}
    where scorito_player_id is not null
    group by scorito_player_id, competition
),

actual as (
    select player_id, competition, sum(scorito_points) as scorito_points
    from {{ ref('silver_scorito_history') }}
    where season = '2026-2027'
    group by player_id, competition
    having sum(scorito_points) <> 0
),

known as (
    select * from {{ ref('known_discrepancies') }}
)

select
    a.player_id                                         as scorito_player_id,
    a.competition,
    e.cleaned_name,
    e.team,
    e.team ilike 'Jong %'                               as is_reserve_team,
    e.games,
    e.estimated_points,
    a.scorito_points,
    e.estimated_points - a.scorito_points               as points_diff,
    case
        when e.scorito_player_id is null                   then 'not_estimated'
        when e.estimated_points = a.scorito_points         then 'exact'
        when k.points_diff = e.estimated_points - a.scorito_points
                                                           then 'explained'
        else 'unexplained'
    end                                                 as status,
    k.reason                                            as discrepancy_reason
from actual a
left join estimated e
    on a.player_id = e.scorito_player_id and a.competition = e.competition
left join known k
    on a.player_id = k.scorito_player_id and a.competition = k.competition
