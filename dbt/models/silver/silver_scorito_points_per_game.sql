-- Scorito points reconstructed per player per game from FBref match stats.
-- Covers: playing time, goals, assists, penalties, cards, clean sheet, goals conceded, team result,
-- penalty saves, own goals.
-- Roll up pts_total_estimated per player to compare against silver_scorito_history.
-- Position tier comes from Scorito (1=keeper,2=defender,4=midfielder,8=forward) — the ground truth
-- for their scoring rules. FBref position is kept for reference only.

with own_goals as (
    select match_id, cleaned_name, count(*) as own_goals
    from {{ ref('silver_fbref_events') }}
    where event_type = 'own_goal'
    group by match_id, cleaned_name
),

-- Manual fixes where Scorito records a goal, assist or card differently than FBref
goal_corrections as (
    select match_id, cleaned_name,
           sum(goals_delta) as goals_delta, sum(own_goals_delta) as own_goals_delta,
           sum(assists_delta) as assists_delta, sum(yellow_cards_delta) as yellow_cards_delta
    from {{ ref('goal_corrections') }}
    group by match_id, cleaned_name
),

match_stats as (
    select
        ms.* exclude (goals, assists, yellow_cards),
        ms.goals + coalesce(gc.goals_delta, 0)                              as goals,
        ms.assists + coalesce(gc.assists_delta, 0)                          as assists,
        ms.yellow_cards + coalesce(gc.yellow_cards_delta, 0)                as yellow_cards,
        coalesce(og.own_goals, 0) + coalesce(gc.own_goals_delta, 0)         as own_goals
    from {{ ref('silver_fbref_match_stats') }} ms
    left join own_goals og        on ms.match_id = og.match_id and ms.cleaned_name = og.cleaned_name
    left join goal_corrections gc on ms.match_id = gc.match_id and ms.cleaned_name = gc.cleaned_name
),

schedule as (
    select * from {{ ref('silver_fbref_schedule') }}
),

lineup as (
    select match_id, team, cleaned_name, position, is_starter
    from {{ ref('silver_fbref_lineup') }}
),

-- For each game where a team missed a penalty, award a save to the opposing starter GK
penalty_saves as (
    select lu.match_id, lu.cleaned_name, sum(pm.missed) as penalty_saves
    from (
        select match_id, team,
            sum(greatest(penalties_attempted - penalties_scored, 0)) as missed
        from {{ ref('silver_fbref_match_stats') }}
        group by match_id, team
        having sum(greatest(penalties_attempted - penalties_scored, 0)) > 0
    ) pm
    join lineup lu
        on lu.match_id = pm.match_id
        and lu.team    != pm.team
        and lu.position = 'GK'
        and lu.is_starter = true
    group by lu.match_id, lu.cleaned_name
),

scorito_players as (
    -- The registry has a row per club a player was registered with, and the position can differ
    -- per club; the latest registration (highest team_player_id) holds the current position
    select player_id, position as scorito_position
    from {{ ref('silver_scorito_players') }}
    qualify row_number() over (partition by player_id order by team_player_id desc) = 1
),

player_match as (
    -- Deduplicate: one Scorito player_id per FBref cleaned name (prefer exact match)
    select player_id, fbref_cleaned_name
    from {{ ref('silver_player_match') }}
    where player_id is not null
    qualify row_number() over (
        partition by fbref_cleaned_name
        order by case match_type
            when 'exact'              then 1
            when 'manual'             then 2
            when 'exact_transferred'  then 3
            when 'fuzzy'              then 4
            else 5
        end
    ) = 1
),

-- Normalize team name for matching: strip common suffixes/abbreviations
-- PSV Eindhoven → PSV, Sparta Rotterdam → Sparta R. both appear in schedule
-- Use first word of match_team as fallback match against schedule names
player_game as (
    select
        ms.*,
        pm.player_id                                                        as scorito_player_id,
        sch.round,
        -- Scorito moves some players to another position mid-season; the registry may show either one
        coalesce(
            case when sch.round >= pc.from_round then pc.new_position else pc.old_position end,
            sp.scorito_position
        )                                                                   as scorito_position,
        coalesce(lu.is_starter, true)                                       as is_starter,
        coalesce(ps.penalty_saves, 0)                                       as penalty_saves,
        -- Scorito position is authoritative for scoring tier; FBref position kept for reference
        case coalesce(
            case when sch.round >= pc.from_round then pc.new_position else pc.old_position end,
            sp.scorito_position
        )
            when 1 then 'keeper'
            when 2 then 'defender'
            when 4 then 'midfielder'
            when 8 then 'forward'
            -- fallback: use FBref position codes when no Scorito match
            else case
                when split_part(ms.position, ',', 1) = 'GK'
                    then 'keeper'
                when split_part(ms.position, ',', 1) in ('DF','CB','LB','RB','WB')
                    then 'defender'
                when split_part(ms.position, ',', 1) in ('FW','ST','LW','RW','CF','SS')
                    then 'forward'
                else 'midfielder'
            end
        end                                                                 as pos_tier,
        sch.home_team,
        sch.away_team,
        sch.home_score,
        sch.away_score,
        sch.result,
        case
            when ms.team = sch.home_team                                                        then 'home'
            when ms.team = sch.away_team                                                        then 'away'
            -- fuzzy fallback: schedule may abbreviate (PSV Eindhoven→PSV, Sparta Rotterdam→Sparta R.)
            when split_part(ms.team, ' ', 1) = split_part(sch.home_team, ' ', 1)               then 'home'
            when split_part(ms.team, ' ', 1) = split_part(sch.away_team, ' ', 1)               then 'away'
            else 'away'
        end                                                                 as venue,
        case
            when ms.team = sch.home_team
              or (split_part(ms.team,' ',1) = split_part(sch.home_team,' ',1)
                  and ms.team != sch.away_team)
            then sch.away_score
            else sch.home_score
        end                                                                 as team_goals_conceded,
        case
            when ms.team = sch.home_team
              or (split_part(ms.team,' ',1) = split_part(sch.home_team,' ',1)
                  and ms.team != sch.away_team)
            then sch.home_score
            else sch.away_score
        end                                                                 as team_goals_scored
    from match_stats ms
    left join schedule sch        on ms.match_id = sch.game_id
    left join player_match pm     on ms.cleaned_name = pm.fbref_cleaned_name
    left join scorito_players sp  on pm.player_id = sp.player_id
    left join {{ ref('position_changes') }} pc
        on pm.player_id = pc.scorito_player_id and ms.competition = pc.competition
    left join lineup lu           on ms.match_id = lu.match_id and ms.cleaned_name = lu.cleaned_name
    left join penalty_saves ps    on ms.match_id = ps.match_id and ms.cleaned_name = ps.cleaned_name
),

scored as (
    select
        *,

        -- Regular goals (non-penalty)
        greatest(goals - penalties_scored, 0) as regular_goals,

        -- Penalty misses
        greatest(penalties_attempted - penalties_scored, 0) as penalties_missed,

        -- ── Points breakdown ──────────────────────────────────────────────

        -- Playing time (≥45 min)
        case when played_45_min then
            case pos_tier when 'keeper' then 36 when 'defender' then 36 else 28 end
        else 0 end as pts_playing_time,

        -- Pinch-hitter: substitute who entered with <45 min remaining (not a starter sent off / subbed off early)
        case when not played_45_min and not is_starter then 2 else 1 end as pinch_multiplier,

        -- Regular goals (position-dependent, ×2 if pinch-hitter)
        greatest(goals - penalties_scored, 0) *
            case pos_tier when 'keeper' then 128 when 'defender' then 96 when 'midfielder' then 80 else 64 end *
            case when not played_45_min and not is_starter then 2 else 1 end as pts_goals,

        -- Penalty goals (64 for all positions, ×2 if pinch-hitter)
        penalties_scored * 64 *
            case when not played_45_min and not is_starter then 2 else 1 end as pts_penalties_scored,

        -- Hattrick bonus (if ≥3 goals in one match, ×2 if pinch-hitter)
        case when goals >= 3 then
            case pos_tier when 'keeper' then 128 when 'defender' then 96 when 'midfielder' then 80 else 64 end
        else 0 end *
            case when not played_45_min and not is_starter then 2 else 1 end as pts_hattrick,

        -- Assists (position-dependent, ×2 if pinch-hitter)
        assists *
            case pos_tier when 'keeper' then 64 when 'defender' then 48 when 'midfielder' then 40 else 32 end *
            case when not played_45_min and not is_starter then 2 else 1 end as pts_assists,

        -- Penalty miss (−64 all positions, ×2 if pinch-hitter)
        greatest(penalties_attempted - penalties_scored, 0) * -64 *
            case when not played_45_min and not is_starter then 2 else 1 end as pts_penalty_miss,

        -- Cards (yellow cards not counted separately when player also receives red)
        case when red_cards > 0 then 0 else yellow_cards * -24 end as pts_yellow_cards,
        red_cards * -48 as pts_red_cards,

        -- Own goal (−32 all positions, ×2 if pinch-hitter)
        own_goals * -32 *
            case when not played_45_min and not is_starter then 2 else 1 end as pts_own_goals,

        -- Penalty saves (keeper only, 64 pts each)
        penalty_saves * 64 as pts_penalty_saves,

        -- Team result (≥45 min)
        case when played_45_min then
            case
                when (venue = 'home' and result = 'H')
                  or (venue = 'away' and result = 'A') then 18
                when result = 'D'                       then 6
                else 0
            end else 0
        end as pts_team_result,

        -- Clean sheet (≥45 min, forwards always 0)
        case when played_45_min and team_goals_conceded = 0 then
            case pos_tier when 'keeper' then 64 when 'defender' then 48 when 'midfielder' then 24 else 0 end
        else 0 end as pts_clean_sheet,

        -- Goals conceded deduction (per 2 goals, ≥45 min, forwards always 0)
        case when played_45_min then
            floor(team_goals_conceded / 2) *
            case pos_tier when 'keeper' then -24 when 'defender' then -24 when 'midfielder' then -12 else 0 end
        else 0 end as pts_goals_conceded

    from player_game
)

select
    scorito_player_id,
    player,
    cleaned_name,
    team,
    competition,
    season,
    match_id,
    round,
    position,
    minutes,
    is_starter,
    played_45_min,
    pinch_multiplier,
    goals,
    regular_goals,
    penalties_scored,
    penalties_attempted,
    penalties_missed,
    assists,
    own_goals,
    yellow_cards,
    red_cards,
    result,
    venue,
    team_goals_scored,
    team_goals_conceded,

    scorito_position,
    pos_tier,

    penalty_saves,

    -- Points per category
    pts_playing_time,
    pts_goals,
    pts_penalties_scored,
    pts_hattrick,
    pts_assists,
    pts_penalty_miss,
    pts_yellow_cards,
    pts_red_cards,
    pts_own_goals,
    pts_penalty_saves,
    pts_team_result,
    pts_clean_sheet,
    pts_goals_conceded,

    pts_playing_time
    + pts_goals
    + pts_penalties_scored
    + pts_hattrick
    + pts_assists
    + pts_penalty_miss
    + pts_yellow_cards
    + pts_red_cards
    + pts_own_goals
    + pts_penalty_saves
    + pts_team_result
    + pts_clean_sheet
    + pts_goals_conceded                as pts_total_estimated

from scored
