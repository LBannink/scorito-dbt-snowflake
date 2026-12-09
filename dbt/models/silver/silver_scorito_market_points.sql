select
    marketid        as market_id,
    teamplayerid    as team_player_id,
    playerid        as player_id,
    points          as scorito_points,
    competition
from {{ source('bronze', 'bronze_scorito_market_points') }}
