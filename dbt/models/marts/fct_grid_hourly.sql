-- One row per hour: demand, supply mix, breakdowns and load-shedding.
-- This is the main table for the dashboard and the forecasting models.

with hours as (
    select hour_start from {{ ref('stg_eskom__system_demand') }}
    union
    select hour_start from {{ ref('stg_eskom__station_build_up') }}
    union
    select hour_start from {{ ref('stg_eskom__unplanned_outages') }}
),

joined as (
    select
        hours.hour_start,
        demand.residual_demand_mw,
        demand.contracted_demand_mw,
        demand.eskom_residual_forecast_mw,
        demand.eskom_contracted_forecast_mw,
        supply.coal_mw,
        supply.nuclear_mw,
        supply.imports_mw,
        coalesce(supply.eskom_ocgt_mw, 0)
            + coalesce(supply.eskom_gas_mw, 0)
            + coalesce(supply.ipp_ocgt_mw, 0) as diesel_and_gas_mw,
        coalesce(supply.hydro_mw, 0) + coalesce(supply.pumped_storage_mw, 0) as hydro_mw,
        supply.wind_mw,
        coalesce(supply.solar_pv_mw, 0) + coalesce(supply.solar_csp_mw, 0) as solar_mw,
        supply.other_renewables_mw,
        supply.interruptible_load_mw,
        coalesce(supply.load_shed_mw, 0) as load_shed_mw,
        outages.unplanned_outage_mw,
        supply.hour_start is not null as has_supply_data
    from hours
    left join {{ ref('stg_eskom__system_demand') }} as demand
        on hours.hour_start = demand.hour_start
    left join {{ ref('stg_eskom__station_build_up') }} as supply
        on hours.hour_start = supply.hour_start
    left join {{ ref('stg_eskom__unplanned_outages') }} as outages
        on hours.hour_start = outages.hour_start
)

select
    hour_start,
    cast(hour_start as date) as date_day,
    extract(hour from hour_start) as hour_of_day,
    residual_demand_mw,
    contracted_demand_mw,
    eskom_residual_forecast_mw,
    eskom_contracted_forecast_mw,
    coal_mw,
    nuclear_mw,
    imports_mw,
    diesel_and_gas_mw,
    hydro_mw,
    wind_mw,
    solar_mw,
    other_renewables_mw,
    coalesce(wind_mw, 0) + solar_mw + coalesce(other_renewables_mw, 0) as renewables_mw,
    interruptible_load_mw,
    unplanned_outage_mw,
    load_shed_mw,
    has_supply_data,
    load_shed_mw >= {{ var('load_shedding_threshold_mw') }} as is_load_shedding,
    -- Rough stage estimate: Eskom sheds about 1,000 MW per stage
    case
        when load_shed_mw >= {{ var('load_shedding_threshold_mw') }}
            then greatest(1, round(load_shed_mw / {{ var('mw_per_stage') }}))
        else 0
    end as estimated_stage
from joined
