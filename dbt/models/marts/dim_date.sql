-- Calendar for every day in the data, with South African public holidays.
-- Eskom's financial year runs from April to March.

with days as (
    select distinct date_day from {{ ref('fct_grid_daily') }}
)

select
    days.date_day,
    extract(year from days.date_day) as calendar_year,
    extract(month from days.date_day) as month_number,
    {{ day_of_week_iso('days.date_day') }} as day_of_week,
    {{ day_of_week_iso('days.date_day') }} in (6, 7) as is_weekend,
    holidays.holiday_date is not null as is_public_holiday,
    holidays.holiday_name,
    case
        when extract(month from days.date_day) >= 4 then extract(year from days.date_day) + 1
        else extract(year from days.date_day)
    end as eskom_financial_year,
    case
        when extract(month from days.date_day) in (6, 7, 8) then 'Winter'
        when extract(month from days.date_day) in (12, 1, 2) then 'Summer'
        when extract(month from days.date_day) in (3, 4, 5) then 'Autumn'
        else 'Spring'
    end as season
from days
left join {{ ref('sa_public_holidays') }} as holidays
    on days.date_day = holidays.holiday_date
