-- One row per day. "Did load-shedding happen?" is answered at this grain, which is
-- also the grain of the "will there be load-shedding tomorrow?" forecast.

select
    date_day,
    max(residual_demand_mw) as peak_residual_demand_mw,
    avg(residual_demand_mw) as avg_residual_demand_mw,
    sum(residual_demand_mw) / 1000.0 as residual_demand_gwh,
    max(contracted_demand_mw) as peak_contracted_demand_mw,
    max(eskom_residual_forecast_mw) as eskom_forecast_peak_residual_demand_mw,
    avg(unplanned_outage_mw) as avg_unplanned_outage_mw,
    max(unplanned_outage_mw) as max_unplanned_outage_mw,
    sum(renewables_mw) / nullif(sum(contracted_demand_mw), 0) as renewables_share,
    sum(diesel_and_gas_mw) / 1000.0 as diesel_and_gas_gwh,
    sum(case when is_load_shedding then 1 else 0 end) as load_shedding_hours,
    max(load_shed_mw) as max_load_shed_mw,
    sum(load_shed_mw) / 1000.0 as load_shed_gwh,
    max(estimated_stage) as max_estimated_stage,
    max(case when is_load_shedding then 1 else 0 end) = 1 as had_load_shedding,
    sum(case when residual_demand_mw is not null then 1 else 0 end) as hours_with_demand,
    sum(case when has_supply_data then 1 else 0 end) as hours_with_supply,
    sum(case when unplanned_outage_mw is not null then 1 else 0 end) as hours_with_outages
from {{ ref('fct_grid_hourly') }}
group by date_day
-- Keep only days with actual data, not days that only have Eskom's forecast
having sum(case when residual_demand_mw is not null or has_supply_data then 1 else 0 end) > 0
