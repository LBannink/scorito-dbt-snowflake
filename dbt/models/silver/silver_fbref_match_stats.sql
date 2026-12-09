select
    player,
    cleaned_name,
    team,
    case competition
        when 'NED-Eredivisie'    then 'eredivisie'
        when 'NED-Eerste Divisie' then 'eerste-divisie'
        else lower(competition)
    end                                        as competition,
    season,
    match_id,
    position,
    minutes::int                            as minutes,
    coalesce(goals::int, 0)                 as goals,
    coalesce(assists::int, 0)               as assists,
    coalesce(penalties_scored::int, 0)      as penalties_scored,
    coalesce(penalties_attempted::int, 0)   as penalties_attempted,
    coalesce(yellow_cards::int, 0)          as yellow_cards,
    coalesce(red_cards::int, 0)             as red_cards,
    minutes::int >= 45                      as played_45_min
from {{ source('bronze', 'bronze_fbref_match_stats') }}
where player is not null
  and minutes is not null
