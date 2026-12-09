-- team = the team the event counts for, so for own goals it is the opponent of the player
select
    match_id,
    team,
    player,
    cleaned_name,
    player2,
    event_type,
    minute,
    case competition
        when 'NED-Eredivisie'     then 'eredivisie'
        when 'NED-Eerste Divisie' then 'eerste-divisie'
        else lower(competition)
    end                  as competition,
    season
from {{ source('bronze', 'bronze_fbref_events') }}
where player is not null
