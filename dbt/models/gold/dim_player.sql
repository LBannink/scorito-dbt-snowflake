-- Player dimension: one row per Scorito player in the current registry (both competitions).
-- Current club, competition and position come from the latest club registration.

with registry as (
    select *
    from {{ ref('silver_scorito_players') }}
    qualify row_number() over (partition by player_id order by team_player_id desc) = 1
),

fbref_name as (
    -- FBref name for the player's current competition; any competition as fallback
    select pm.player_id, pm.fbref_player, pm.fbref_cleaned_name, pm.match_type
    from {{ ref('silver_player_match') }} pm
    join registry r on pm.player_id = r.player_id
    where pm.fbref_cleaned_name is not null
    qualify row_number() over (
        partition by pm.player_id
        order by (pm.competition = r.competition) desc, pm.competition
    ) = 1
)

select
    r.player_id,
    trim(coalesce(r.first_name, '') || ' ' || r.last_name)  as player_name,
    r.cleaned_name,
    r.team_name                                             as club,
    r.competition,
    r.position,
    case r.position
        when 1 then 'Keeper'
        when 2 then 'Verdediger'
        when 4 then 'Middenvelder'
        when 8 then 'Aanvaller'
    end                                                     as position_name,
    r.age,
    r.nationality,
    f.fbref_player,
    coalesce(f.fbref_cleaned_name, r.cleaned_name)          as fbref_cleaned_name,
    coalesce(f.match_type, 'name_only')                     as fbref_match_type
from registry r
left join fbref_name f on r.player_id = f.player_id
