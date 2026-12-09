select
    game_id,
    case competition
        when 'NED-Eredivisie'    then 'eredivisie'
        when 'NED-Eerste Divisie' then 'eerste-divisie'
        else lower(competition)
    end                          as competition,
    season,
    round::int                          as round,
    try_to_date(date)                   as match_date,
    home_team,
    away_team,
    home_score::int                     as home_score,
    away_score::int                     as away_score,
    case
        when home_score > away_score  then 'H'
        when away_score > home_score  then 'A'
        when home_score = away_score  then 'D'
    end                                 as result
from {{ source('bronze', 'bronze_fbref_schedule') }}
where home_score is not null
