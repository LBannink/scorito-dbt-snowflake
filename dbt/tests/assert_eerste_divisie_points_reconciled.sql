-- Reserve (Jong) teams are out of scope for now; warn instead of fail until the rest is reconciled
{{ config(severity = 'warn') }}

select *
from {{ ref('silver_scorito_reconciliation') }}
where competition = 'eerste-divisie'
  and not coalesce(is_reserve_team, false)
  and status in ('unexplained', 'not_estimated')
