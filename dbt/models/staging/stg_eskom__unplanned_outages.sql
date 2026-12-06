-- Hourly capacity lost to breakdowns, in MW.
-- UCLF = unplanned capability loss factor, OCLF = other capability loss factor.

select
    hour_start,
    {{ pivot_metric('hourly_uclf_oclf', 'unplanned_outage_mw') }}
from {{ ref('stg_eskom__observations') }}
where dataset = 'unplanned_outages'
group by hour_start
