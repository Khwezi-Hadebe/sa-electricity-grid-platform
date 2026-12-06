-- The daily table must agree with the hourly table on load-shedding hours.
-- Returns the days where they disagree (a passing test returns no rows).

with hourly as (
    select
        date_day,
        sum(case when is_load_shedding then 1 else 0 end) as load_shedding_hours
    from {{ ref('fct_grid_hourly') }}
    group by date_day
)

select daily.date_day
from {{ ref('fct_grid_daily') }} as daily
inner join hourly on daily.date_day = hourly.date_day
where daily.load_shedding_hours <> hourly.load_shedding_hours
