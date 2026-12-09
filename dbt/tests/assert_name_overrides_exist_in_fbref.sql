-- An override pointing at a name FBref doesn't use would leave the player unmatched
select o.*
from {{ ref('player_name_overrides') }} o
where o.fbref_cleaned_name not in (select cleaned_name from {{ ref('silver_fbref_match_stats') }})
  and o.fbref_cleaned_name not in (select cleaned_name from {{ ref('silver_fbref_stats') }})
