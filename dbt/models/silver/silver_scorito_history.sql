-- Scorito player points per historical market season.
-- season and competition are embedded by the scraper (no join needed).

select
    playerid        as player_id,
    teamplayerid    as team_player_id,
    marketid        as market_id,
    points          as scorito_points,
    competition,
    season
from {{ source('bronze', 'bronze_scorito_market_history') }}
