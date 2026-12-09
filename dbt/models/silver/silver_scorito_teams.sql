select
    id              as team_id,
    name            as team_name,
    nameshort       as team_short_name,
    competition
from {{ source('bronze', 'bronze_scorito_teams') }}
