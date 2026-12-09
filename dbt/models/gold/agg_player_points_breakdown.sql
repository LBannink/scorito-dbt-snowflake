-- Current season: how each player scored his points, one row per player per competition.
-- Categories are summed from fct_player_match_points; the official Scorito total and the
-- reconciliation status show how far the breakdown can be trusted.

with per_category as (
    select
        player_id,
        competition,
        count(*)                    as matches,
        sum(minutes)                as minutes,
        sum(pts_playing_time)       as pts_playing_time,
        sum(pts_goals)              as pts_goals,
        sum(pts_assists)            as pts_assists,
        sum(pts_team_result)        as pts_team_result,
        sum(pts_clean_sheet)        as pts_clean_sheet,
        sum(pts_goals_conceded)     as pts_goals_conceded,
        sum(pts_cards)              as pts_cards,
        sum(pts_penalties)          as pts_penalties,
        sum(pts_own_goals)          as pts_own_goals,
        sum(pts_total)              as pts_total
    from {{ ref('fct_player_match_points') }}
    group by player_id, competition
)

select
    c.*,
    r.scorito_points,
    r.status                        as reconciliation_status
from per_category c
join {{ ref('dim_player') }} d on c.player_id = d.player_id
-- inner join: only player/competition combinations Scorito actually scored this season
join {{ ref('silver_scorito_reconciliation') }} r
    on c.player_id = r.scorito_player_id and c.competition = r.competition
