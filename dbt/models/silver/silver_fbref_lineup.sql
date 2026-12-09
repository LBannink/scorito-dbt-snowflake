select
    match_id,
    player,
    cleaned_name,
    team,
    case competition
        when 'NED-Eredivisie'     then 'eredivisie'
        when 'NED-Eerste Divisie' then 'eerste-divisie'
        else lower(competition)
    end                  as competition,
    season,
    position,
    is_starter::boolean  as is_starter,
    minutes::int         as minutes
from {{ source('bronze', 'bronze_fbref_lineup') }}
where player is not null
