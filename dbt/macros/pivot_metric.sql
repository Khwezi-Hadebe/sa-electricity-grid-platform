{#
  Pick one metric out of the long-format observations, inside a GROUP BY hour_start.
  Usage: {{ pivot_metric('residual_demand', 'residual_demand_mw') }}
#}
{% macro pivot_metric(metric, alias) -%}
    max(case when metric = '{{ metric }}' then value end) as {{ alias }}
{%- endmacro %}
