select
    player,
    cleaned_name,
    competition,
    season,
    team,
    matches_played::int     as matches_played,
    minutes::int            as minutes,
    goals::int              as goals,
    assists::int            as assists,
    yellow_cards::int       as yellow_cards,
    red_cards::int          as red_cards,
    round(xg::float, 2)     as xg,
    round(xag::float, 2)    as xag
from {{ source('bronze', 'bronze_fbref_player_stats') }}
where player is not null
