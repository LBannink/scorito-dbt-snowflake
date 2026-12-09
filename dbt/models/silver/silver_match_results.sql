select
    match_id,
    season,
    try_to_number(matchday)             as matchday,
    status,
    try_to_date(date)                   as match_date,
    home_team,
    away_team,
    home_team_id,
    away_team_id,
    home_score::int                     as home_score,
    away_score::int                     as away_score,
    winner,
    home_score::int - away_score::int   as goal_diff,
    case winner
        when 'HOME_TEAM' then 'H'
        when 'AWAY_TEAM' then 'A'
        when 'DRAW'      then 'D'
    end                                 as result
from {{ source('bronze', 'bronze_match_results') }}
