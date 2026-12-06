-- Hourly generation by source and demand-side reductions, in MW.

select
    hour_start,
    {{ pivot_metric('thermal_gen_excl_pumping_and_sco', 'coal_mw') }},
    {{ pivot_metric('nuclear_generation', 'nuclear_mw') }},
    {{ pivot_metric('international_imports', 'imports_mw') }},
    {{ pivot_metric('eskom_ocgt_generation', 'eskom_ocgt_mw') }},
    {{ pivot_metric('eskom_gas_generation', 'eskom_gas_mw') }},
    {{ pivot_metric('dispatchable_ipp_ocgt', 'ipp_ocgt_mw') }},
    {{ pivot_metric('hydro_water_generation', 'hydro_mw') }},
    {{ pivot_metric('pumped_water_generation', 'pumped_storage_mw') }},
    {{ pivot_metric('wind', 'wind_mw') }},
    {{ pivot_metric('pv', 'solar_pv_mw') }},
    {{ pivot_metric('csp', 'solar_csp_mw') }},
    {{ pivot_metric('other_re', 'other_renewables_mw') }},
    {{ pivot_metric('ios_excl_ils_and_mlr', 'interruptible_supply_mw') }},
    {{ pivot_metric('ils_usage', 'interruptible_load_mw') }},
    -- Manual Load Reduction is the load Eskom sheds: this is load-shedding, in MW
    {{ pivot_metric('manual_load_reduction_mlr', 'load_shed_mw') }}
from {{ ref('stg_eskom__observations') }}
where dataset = 'station_build_up'
group by hour_start
