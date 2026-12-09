-- Fact: one row per player per competition per season.
-- Scorito points are the official totals; stats come from FBref season stats.
-- Price is the season price from dim_player_price (available from 2024-2025 on).
-- Only players in the current Scorito registry: the API has no names for players who left.

with points as (
    select player_id, competition, season, sum(scorito_points) as scorito_points
    from {{ ref('silver_scorito_history') }}
    group by player_id, competition, season
),

price as (
    select player_id, competition, season, price, position
    from {{ ref('dim_player_price') }}
    where is_season_price
),

fbref as (
    select
        cleaned_name,
        case
            when competition ilike '%Eredivisie%' then 'eredivisie'
            when competition ilike '%Eerste%'     then 'eerste-divisie'
        end                                     as competition,
        season,
        sum(matches_played)                     as matches_played,
        sum(minutes)                            as minutes,
        sum(goals)                              as goals,
        sum(assists)                            as assists,
        sum(yellow_cards)                       as yellow_cards,
        sum(red_cards)                          as red_cards,
        sum(xg)                                 as xg,
        sum(xag)                                as xag
    from {{ ref('silver_fbref_stats') }}
    group by 1, 2, 3
)

select
    p.player_id,
    p.competition,
    p.season,
    -- price rows carry the position of that season; before 2024-2025 fall back to the current one
    coalesce(pr.position, d.position)                               as position,
    pr.price,
    p.scorito_points,
    coalesce(f.matches_played, 0)                                   as matches_played,
    coalesce(f.minutes, 0)                                          as minutes,
    coalesce(f.goals, 0)                                            as goals,
    coalesce(f.assists, 0)                                          as assists,
    coalesce(f.yellow_cards, 0)                                     as yellow_cards,
    coalesce(f.red_cards, 0)                                        as red_cards,
    f.xg,
    f.xag,
    f.cleaned_name is not null                                      as has_fbref_stats,
    round(p.scorito_points / nullif(pr.price / 1e6, 0), 1)          as points_per_million,
    round(coalesce(f.minutes, 0) / nullif(pr.price / 1e6, 0), 0)    as minutes_per_million,
    round(p.scorito_points * 90 / nullif(f.minutes, 0), 1)          as points_per_90
from points p
join {{ ref('dim_player') }} d on p.player_id = d.player_id
left join price pr
    on p.player_id = pr.player_id and p.competition = pr.competition and p.season = pr.season
left join fbref f
    on d.fbref_cleaned_name = f.cleaned_name and p.competition = f.competition and p.season = f.season
