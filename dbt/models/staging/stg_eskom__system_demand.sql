-- Hourly demand, actual and Eskom's own forecast, in MW.
-- Residual demand = demand that Eskom's dispatchable fleet must meet
-- (RSA contracted demand minus renewables bought from independent producers).
-- The forecast for an hour is only published before that hour happens, so the
-- value kept here is Eskom's most recent forecast for it.

select
    hour_start,
    {{ pivot_metric('residual_demand', 'residual_demand_mw') }},
    {{ pivot_metric('rsa_contracted_demand', 'contracted_demand_mw') }},
    {{ pivot_metric('residual_forecast', 'eskom_residual_forecast_mw') }},
    {{ pivot_metric('rsa_contracted_forecast', 'eskom_contracted_forecast_mw') }}
from {{ ref('stg_eskom__observations') }}
where dataset = 'system_demand'
group by hour_start
