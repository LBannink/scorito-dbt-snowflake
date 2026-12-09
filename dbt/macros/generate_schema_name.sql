{#
    Use the layer name as the schema name (BRONZE, SILVER, GOLD) instead of dbt's default
    <target_schema>_<custom_schema> (RAW_SILVER, RAW_GOLD).
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema | trim | upper }}
    {%- else -%}
        {{ custom_schema_name | trim | upper }}
    {%- endif -%}
{%- endmacro %}
