-- Every Eredivisie player must match Scorito exactly or have a documented discrepancy
select *
from {{ ref('silver_scorito_reconciliation') }}
where competition = 'eredivisie'
  and status in ('unexplained', 'not_estimated')
