{# ISO day of week (Monday = 1 ... Sunday = 7), written once per warehouse. #}
{% macro day_of_week_iso(date_column) -%}
    {{ return(adapter.dispatch('day_of_week_iso')(date_column)) }}
{%- endmacro %}

{% macro default__day_of_week_iso(date_column) -%}
    extract(isodow from {{ date_column }})
{%- endmacro %}

{% macro snowflake__day_of_week_iso(date_column) -%}
    dayofweekiso({{ date_column }})
{%- endmacro %}
