-- Type 2 slowly changing dimension of Scorito prices: one row per price period.
-- Prices change mostly in the preseason; the latest period of a market is the price for that season.

select
    price_id,
    player_id,
    competition,
    season,
    team_player_id,
    team_id,
    position,
    price,
    valid_from,
    coalesce(
        valid_to,
        lead(valid_from) over (partition by player_id, competition, season order by valid_from, price_id)
    )                                                                   as valid_to,
    row_number() over (
        partition by player_id, competition, season
        order by valid_from desc, price_id desc
    ) = 1                                                               as is_season_price
from {{ ref('silver_scorito_prices') }}
