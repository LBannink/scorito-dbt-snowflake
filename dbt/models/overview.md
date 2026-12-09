{% docs __overview__ %}
# Scorito points on Snowflake + dbt

Reconstructs Scorito fantasy football points (Eredivisie and Eerste Divisie, 2026-2027) per player
per match from public FBref data, and reconciles them against Scorito's official totals.

**Layers**
- **bronze** (schema `BRONZE`): raw scrapes of FBref, Scorito and football-data.org, loaded as-is,
  plus the seeds (hand-maintained business rules).
- **silver** (schema `SILVER`, views): cleaned sources, player matching across sources, points per
  match, and the reconciliation against Scorito.
- **gold** (schema `GOLD`, tables): a small star schema for picking a Scorito team.
  `dim_player`, `dim_player_price` (type 2 SCD), `fct_player_season`, `fct_player_match_points`
  and `agg_player_points_breakdown`, used by the exposure `spelers_zoeken`.

**Business rules as seeds**, version-controlled and tested:
`player_name_overrides`, `position_changes`, `goal_corrections`, `known_discrepancies`,
`scorito_market_seasons`.

**Quality gate:** `silver_scorito_reconciliation` plus the test `assert_eredivisie_points_reconciled`
fail the build when any Eredivisie player's points differ from Scorito without a documented reason.
{% enddocs %}
