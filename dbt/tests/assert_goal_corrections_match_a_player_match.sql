-- A correction that doesn't line up with an FBref player in that match would be silently ignored
select gc.*
from {{ ref('goal_corrections') }} gc
left join {{ ref('silver_fbref_match_stats') }} ms
    on gc.match_id = ms.match_id and gc.cleaned_name = ms.cleaned_name
where ms.match_id is null
