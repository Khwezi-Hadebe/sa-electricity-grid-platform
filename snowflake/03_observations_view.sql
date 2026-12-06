-- raw.eskom_observations in Snowflake: the same long format the local loader writes
-- to PostgreSQL, so the dbt project (source eskom.eskom_observations) runs unchanged.
-- UNPIVOT drops NULLs, matching the local loader which drops empty cells.

use schema grid.raw;

create or replace view eskom_observations as
with station as (
    select
        regexp_replace(source_file, '^.*/|\\.csv$', '') as snapshot_id,
        "Date_Time_Hour_Beginning" as hour_start,
        "Thermal_Gen_Excl_Pumping_and_SCO" as thermal_gen_excl_pumping_and_sco,
        "Eskom_OCGT_SCO_Pumping" as eskom_ocgt_sco_pumping,
        "Eskom_Gas_SCO_Pumping" as eskom_gas_sco_pumping,
        "Hydro_Water_SCO_Pumping" as hydro_water_sco_pumping,
        "Pumped_Water_SCO_Pumping" as pumped_water_sco_pumping,
        "Thermal_Generation" as thermal_generation,
        "Nuclear_Generation" as nuclear_generation,
        "International_Imports" as international_imports,
        "Eskom_OCGT_Generation" as eskom_ocgt_generation,
        "Eskom_Gas_Generation" as eskom_gas_generation,
        "Dispatchable_IPP_OCGT" as dispatchable_ipp_ocgt,
        "Hydro_Water_Generation" as hydro_water_generation,
        "Pumped_Water_Generation" as pumped_water_generation,
        "IOS_Excl_ILS_and_MLR" as ios_excl_ils_and_mlr,
        "ILS_Usage" as ils_usage,
        "Manual_Load_Reduction_MLR" as manual_load_reduction_mlr,
        "Wind" as wind,
        "PV" as pv,
        "CSP" as csp,
        "Other_RE" as other_re
    from station_build_up_landing
),

demand as (
    select
        regexp_replace(source_file, '^.*/|\\.csv$', '') as snapshot_id,
        "DateTimeKey" as hour_start,
        "Residual Forecast" as residual_forecast,
        "RSA Contracted Forecast" as rsa_contracted_forecast,
        "Residual Demand" as residual_demand,
        "RSA Contracted Demand" as rsa_contracted_demand
    from system_demand_landing
),

outages as (
    select
        regexp_replace(source_file, '^.*/|\\.csv$', '') as snapshot_id,
        "DateTimeKey" as hour_start,
        "Hourly UCLF+OCLF" as hourly_uclf_oclf
    from unplanned_outages_landing
),

unioned as (
    select 'station_build_up' as dataset, snapshot_id, hour_start, lower(metric) as metric, value
    from station unpivot (value for metric in (
        thermal_gen_excl_pumping_and_sco, eskom_ocgt_sco_pumping, eskom_gas_sco_pumping,
        hydro_water_sco_pumping, pumped_water_sco_pumping, thermal_generation,
        nuclear_generation, international_imports, eskom_ocgt_generation,
        eskom_gas_generation, dispatchable_ipp_ocgt, hydro_water_generation,
        pumped_water_generation, ios_excl_ils_and_mlr, ils_usage,
        manual_load_reduction_mlr, wind, pv, csp, other_re
    ))
    union all
    select 'system_demand', snapshot_id, hour_start, lower(metric), value
    from demand unpivot (value for metric in (
        residual_forecast, rsa_contracted_forecast, residual_demand, rsa_contracted_demand
    ))
    union all
    select 'unplanned_outages', snapshot_id, hour_start, lower(metric), value
    from outages unpivot (value for metric in (hourly_uclf_oclf))
)

select
    dataset,
    snapshot_id,
    -- snapshot ids start with the publish time, e.g. 20221103T061049_Station_Build_Up-12
    to_timestamp_ntz(left(snapshot_id, 15), 'YYYYMMDD"T"HH24MISS') as published_at,
    hour_start,
    metric,
    round(value, 3) as value
from unioned;

grant select on view eskom_observations to role transformer;
