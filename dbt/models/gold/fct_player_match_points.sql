-- Fact: one row per player per match for the current season, with the reconstructed
-- Scorito points split per category. Grain and measures come from silver_scorito_points_per_game.

select
    scorito_player_id                           as player_id,
    match_id,
    competition,
    season,
    round,
    team,
    pos_tier,
    minutes,
    is_starter,
    pinch_multiplier,
    goals,
    assists,
    own_goals,
    yellow_cards,
    red_cards,
    penalty_saves,
    pts_playing_time,
    pts_goals + pts_penalties_scored + pts_hattrick as pts_goals,
    pts_assists,
    pts_team_result,
    pts_clean_sheet,
    pts_goals_conceded,
    pts_yellow_cards + pts_red_cards                as pts_cards,
    pts_penalty_miss + pts_penalty_saves            as pts_penalties,
    pts_own_goals,
    pts_total_estimated                             as pts_total
from {{ ref('silver_scorito_points_per_game') }}
where scorito_player_id is not null
