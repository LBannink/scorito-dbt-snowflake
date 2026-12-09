select
    playerid            as player_id,
    id                  as team_player_id,
    firstname           as first_name,
    lastname            as last_name,
    cleaned_name,
    competition,
    teamid              as team_id,
    teamname            as team_name,
    playerposition      as position,
    age,
    nationality
from {{ source('bronze', 'bronze_scorito_players') }}
