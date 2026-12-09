{% docs __overview__ %}
# Scorito points on Snowflake + dbt

Reconstructs Scorito fantasy football points (Eredivisie and Eerste Divisie, 2026-2027) per player
per match from public FBref data, and reconciles them against Scorito's official totals.

**Layers**
- **bronze** (schema `RAW`): raw scrapes of FBref, Scorito and football-data.org, loaded as-is.
- **silver** (schema `RAW_SILVER`): cleaned sources, player matching across sources, points per
  match, and the reconciliation against Scorito.
- **gold**: planned, a small model for picking a Scorito team (points per million, points by category).

**Business rules as seeds**, version-controlled and tested:
`player_name_overrides`, `position_changes`, `goal_corrections`, `known_discrepancies`.

**Quality gate:** `silver_scorito_reconciliation` plus the test `assert_eredivisie_points_reconciled`
fail the build when any Eredivisie player's points differ from Scorito without a documented reason.
{% enddocs %}
