-- Tiered player matching between Scorito and FBref, one row per Scorito player per competition.
-- Matching signals: cleaned player name + cleaned team name (JW similarity).
-- Team names differ between sources (e.g. "FC Den Bosch" vs "Den Bosch") so
-- JW on cleaned team handles prefix/suffix variations automatically.
-- match_type: 'manual' | 'exact' | 'exact_transferred' | 'fuzzy' | 'unmatched'

with scorito as (
    select
        p.player_id,
        p.first_name,
        p.last_name,
        p.cleaned_name,
        p.competition,
        p.team_name,
        lower(regexp_replace(p.team_name, '[^a-zA-Z0-9]', '')) as cleaned_team,
        p.position,
        coalesce(mp.scorito_points, 0)                          as scorito_points
    from {{ ref('silver_scorito_players') }} p
    left join {{ ref('silver_scorito_market_points') }} mp
        on p.player_id = mp.player_id
        and p.competition = mp.competition
    where coalesce(mp.scorito_points, 0) <> 0
    -- The registry has a row per club registration; the latest one holds the current club
    qualify row_number() over (
        partition by p.player_id, p.competition
        order by p.team_player_id desc
    ) = 1
),

-- FBref: one row per player per competition, using their most recent team.
-- Current-season match stats come first: their names are what the per-game models join on,
-- and FBref sometimes spells a player differently there than in the season stats.
fbref_latest as (
    select cleaned_name, fbref_player, team, cleaned_team, competition, season
    from (
        select
            cleaned_name,
            max(player)                                          as fbref_player,
            team,
            lower(regexp_replace(team, '[^a-zA-Z0-9]', ''))     as cleaned_team,
            competition,
            null                                                 as season,
            sum(minutes)                                         as minutes,
            0                                                    as source_rank
        from {{ ref('silver_fbref_match_stats') }}
        group by cleaned_name, team, competition

        union all

        select
            cleaned_name,
            player,
            team,
            lower(regexp_replace(team, '[^a-zA-Z0-9]', '')),
            case
                when competition ilike '%Eredivisie%' then 'eredivisie'
                when competition ilike '%Eerste%'     then 'eerste-divisie'
            end,
            season,
            minutes,
            1
        from {{ ref('silver_fbref_stats') }}
        where competition ilike '%Eredivisie%'
           or competition ilike '%Eerste%'
    )
    qualify row_number() over (
        partition by cleaned_name, competition
        order by source_rank, season desc nulls first, minutes desc, team
    ) = 1
),

overrides as (
    select * from {{ ref('player_name_overrides') }}
),

-- ── Tier 0: manual override seed — wins over every automatic tier ────────────
manual as (
    select
        s.player_id,
        s.competition,
        s.cleaned_name          as scorito_cleaned_name,
        s.cleaned_team          as scorito_cleaned_team,
        f.fbref_player,
        f.cleaned_name          as fbref_cleaned_name,
        f.cleaned_team          as fbref_cleaned_team,
        100                     as name_similarity,
        jarowinkler_similarity(s.cleaned_team, f.cleaned_team)
                                as team_similarity,
        'manual'                as match_type
    from scorito s
    inner join overrides o
        on  s.player_id = o.scorito_player_id
    inner join fbref_latest f
        on  o.fbref_cleaned_name = f.cleaned_name
        and s.competition        = f.competition
),

unmatched_after_manual as (
    select s.*
    from scorito s
    left join manual m on s.player_id = m.player_id and s.competition = m.competition
    where m.player_id is null
),

-- ── Tier 1: exact name match + team similarity ≥ 80 ──────────────────────────
exact as (
    select
        s.player_id,
        s.competition,
        s.cleaned_name          as scorito_cleaned_name,
        s.cleaned_team          as scorito_cleaned_team,
        f.fbref_player,
        f.cleaned_name          as fbref_cleaned_name,
        f.cleaned_team          as fbref_cleaned_team,
        100                     as name_similarity,
        jarowinkler_similarity(s.cleaned_team, f.cleaned_team)
                                as team_similarity,
        'exact'                 as match_type
    from unmatched_after_manual s
    inner join fbref_latest f
        on  s.cleaned_name = f.cleaned_name
        and s.competition  = f.competition
        and jarowinkler_similarity(s.cleaned_team, f.cleaned_team) >= 80
),

-- ── Tier 2: exact name, team mismatch (likely transferred) ───────────────────
unmatched_after_exact as (
    select s.*
    from unmatched_after_manual s
    left join exact e on s.player_id = e.player_id and s.competition = e.competition
    where e.player_id is null
),

exact_transferred as (
    select
        s.player_id,
        s.competition,
        s.cleaned_name          as scorito_cleaned_name,
        s.cleaned_team          as scorito_cleaned_team,
        f.fbref_player,
        f.cleaned_name          as fbref_cleaned_name,
        f.cleaned_team          as fbref_cleaned_team,
        100                     as name_similarity,
        jarowinkler_similarity(s.cleaned_team, f.cleaned_team)
                                as team_similarity,
        'exact_transferred'     as match_type
    from unmatched_after_exact s
    inner join fbref_latest f
        on  s.cleaned_name = f.cleaned_name
        and s.competition  = f.competition
),

-- ── Tier 3: fuzzy name ≥ 85 + team similarity ≥ 80 ───────────────────────────
unmatched_after_exact_transferred as (
    select s.*
    from unmatched_after_exact s
    left join exact_transferred e on s.player_id = e.player_id and s.competition = e.competition
    where e.player_id is null
),

fuzzy_candidates as (
    select
        u.player_id,
        u.competition,
        u.cleaned_name                                             as scorito_cleaned_name,
        u.cleaned_team                                              as scorito_cleaned_team,
        f.fbref_player,
        f.cleaned_name                                              as fbref_cleaned_name,
        f.cleaned_team                                              as fbref_cleaned_team,
        jarowinkler_similarity(u.cleaned_name, f.cleaned_name)      as name_similarity,
        jarowinkler_similarity(u.cleaned_team, f.cleaned_team)      as team_similarity
    from unmatched_after_exact_transferred u
    cross join fbref_latest f
    where u.competition = f.competition
      and jarowinkler_similarity(u.cleaned_name, f.cleaned_name) >= 85
      and jarowinkler_similarity(u.cleaned_team, f.cleaned_team) >= 80
),

best_fuzzy as (
    select *
    from fuzzy_candidates
    qualify row_number() over (
        partition by player_id, competition
        order by name_similarity desc, team_similarity desc, fbref_cleaned_name
    ) = 1
),

fuzzy as (
    select
        player_id,
        competition,
        scorito_cleaned_name,
        scorito_cleaned_team,
        fbref_player,
        fbref_cleaned_name,
        fbref_cleaned_team,
        name_similarity,
        team_similarity,
        'fuzzy'                 as match_type
    from best_fuzzy
),

-- ── Tier 4: genuinely unmatched ───────────────────────────────────────────────
unmatched as (
    select
        u.player_id,
        u.competition,
        u.cleaned_name          as scorito_cleaned_name,
        u.cleaned_team          as scorito_cleaned_team,
        null                    as fbref_player,
        null                    as fbref_cleaned_name,
        null                    as fbref_cleaned_team,
        null                    as name_similarity,
        null                    as team_similarity,
        'unmatched'             as match_type
    from unmatched_after_exact_transferred u
    left join fuzzy fz on u.player_id = fz.player_id and u.competition = fz.competition
    where fz.player_id is null
)

select * from exact
union all
select * from exact_transferred
union all
select * from fuzzy
union all
select * from manual
union all
select * from unmatched
