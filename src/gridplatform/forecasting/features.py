"""Feature engineering for the two forecasts.

Both forecasts are for "tomorrow", made today. Eskom publishes actual demand about
1.5 days late (on 6 December the file holds actuals up to the end of 4 December),
so for target day D the newest complete day is D-3. Every feature therefore only
uses data from day D-3 or earlier (``DATA_LAG_DAYS``). Keeping this rule in one
place is what stops the evaluation from using data that wouldn't exist yet.
"""

from datetime import date

import holidays
import pandas as pd

DATA_LAG_DAYS = 3
HOURS_PER_DAY = 24

DEMAND_FEATURES = [
    "hour_of_day",
    "day_of_week",
    "month",
    "is_public_holiday",
    "demand_same_hour_lag_3d",
    "demand_same_hour_lag_7d",
    "daily_mean_demand_lag_3d",
]

LOAD_SHEDDING_FEATURES = [
    "load_shedding_hours_last_7d",
    "had_load_shedding_lag_3d",
    "avg_unplanned_outage_mw_last_3d",
    "peak_demand_same_weekday_last_week",
]


def sa_public_holidays(years: range) -> set[date]:
    """South African public holidays (including 'observed' Mondays)."""
    return set(holidays.country_holidays("ZA", years=list(years)))


def to_hourly_series(hourly: pd.DataFrame, column: str) -> pd.Series:
    """Index a column by hour, on a complete hourly grid (missing hours become NaN)."""
    series = hourly.set_index("hour_start")[column].sort_index()
    full_index = pd.date_range(series.index.min(), series.index.max(), freq="h")
    return series.reindex(full_index)


def add_calendar_features(frame: pd.DataFrame, timestamp_column: str) -> pd.DataFrame:
    """Add hour, weekday, month and public-holiday flags from a timestamp column."""
    ts = pd.to_datetime(frame[timestamp_column])
    years = range(ts.dt.year.min(), ts.dt.year.max() + 1)
    holiday_dates = sa_public_holidays(years)
    return frame.assign(
        hour_of_day=ts.dt.hour,
        day_of_week=ts.dt.day_of_week,
        month=ts.dt.month,
        is_public_holiday=ts.dt.date.isin(holiday_dates).astype(int),
    )


def build_demand_frame(demand: pd.Series) -> pd.DataFrame:
    """One row per hour: target ``demand_mw`` plus lagged demand features.

    ``demand`` must be on a complete hourly grid (see ``to_hourly_series``).
    Rows keep NaNs where history is missing; the caller decides what to drop.
    """
    daily = demand.resample("D").agg(["mean", "count"])
    complete_day_mean = daily["mean"].where(daily["count"] == HOURS_PER_DAY)
    day_of_lag = demand.index.normalize() - pd.Timedelta(days=DATA_LAG_DAYS)

    frame = pd.DataFrame(
        {
            "hour_start": demand.index,
            "demand_mw": demand.to_numpy(),
            "demand_same_hour_lag_3d": demand.shift(DATA_LAG_DAYS * HOURS_PER_DAY).to_numpy(),
            "demand_same_hour_lag_7d": demand.shift(7 * HOURS_PER_DAY).to_numpy(),
            "daily_mean_demand_lag_3d": complete_day_mean.reindex(day_of_lag).to_numpy(),
        }
    )
    return add_calendar_features(frame, "hour_start")


def build_load_shedding_frame(daily: pd.DataFrame, until: date | None = None) -> pd.DataFrame:
    """One row per day: target ``had_load_shedding`` plus features from D-3 and earlier.

    ``daily`` is ``analytics.fct_grid_daily``. Days without a full day of supply data
    get a missing target, so they are never used as labels. Pass ``until`` to extend
    the frame to a future day that needs a forecast.
    """
    days = daily.set_index(pd.to_datetime(daily["date_day"])).sort_index()
    last_day = max(days.index.max(), pd.Timestamp(until)) if until else days.index.max()
    days = days.reindex(pd.date_range(days.index.min(), last_day, freq="D"))

    complete = days["hours_with_supply"] == HOURS_PER_DAY
    shed_hours = days["load_shedding_hours"].where(complete)
    had_shedding = days["had_load_shedding"].astype("float").where(complete)
    outages = days["avg_unplanned_outage_mw"]
    peak = days["peak_residual_demand_mw"]

    lag = DATA_LAG_DAYS
    frame = pd.DataFrame(
        {
            "date_day": days.index,
            "had_load_shedding": had_shedding.to_numpy(),
            "load_shedding_hours_last_7d": shed_hours.shift(lag)
            .rolling(7, min_periods=3)
            .sum()
            .to_numpy(),
            "had_load_shedding_lag_3d": had_shedding.shift(lag).to_numpy(),
            "avg_unplanned_outage_mw_last_3d": outages.shift(lag)
            .rolling(3, min_periods=1)
            .mean()
            .to_numpy(),
            "peak_demand_same_weekday_last_week": peak.shift(7).to_numpy(),
        }
    )
    return frame
