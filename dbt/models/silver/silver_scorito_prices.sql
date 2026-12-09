-- Scorito price history: one row per price period per player registration per market.
-- Scorito only serves prices from 2024-2025 on. The latest period per player is the price for the season.

select
    id                                          as price_id,
    teamplayerid                                as team_player_id,
    playerid                                    as player_id,
    playerposition                              as position,
    teamid                                      as team_id,
    price,
    try_to_timestamp_tz(startdatetime)          as valid_from,
    try_to_timestamp_tz(nullif(enddatetime, '')) as valid_to,
    competition,
    season
from {{ source('bronze', 'bronze_scorito_market_prices') }}
