from datetime import date

import numpy as np
import pandas as pd
import pytest

from gridplatform.forecasting.features import (
    add_calendar_features,
    build_demand_frame,
    build_load_shedding_frame,
    to_hourly_series,
)


def hourly_demand(days: int, start: str = "2026-04-01") -> pd.Series:
    """Demand that equals the hour number of the whole series: easy to check lags."""
    index = pd.date_range(start, periods=days * 24, freq="h")
    return pd.Series(np.arange(len(index), dtype=float), index=index)


def test_demand_features_only_use_data_from_three_days_back_or_earlier():
    demand = hourly_demand(days=10)
    frame = build_demand_frame(demand).set_index("hour_start")

    row = frame.loc[pd.Timestamp("2026-04-09 13:00")]
    assert row["demand_mw"] == 8 * 24 + 13
    assert row["demand_same_hour_lag_3d"] == 5 * 24 + 13
    assert row["demand_same_hour_lag_7d"] == 1 * 24 + 13
    # mean of 2026-04-06 (hours 120..143)
    assert row["daily_mean_demand_lag_3d"] == pytest.approx(np.mean(range(120, 144)))


def test_incomplete_days_have_no_daily_mean():
    demand = hourly_demand(days=5)
    demand.iloc[5] = np.nan  # a gap on day one
    frame = build_demand_frame(demand).set_index("hour_start")
    assert np.isnan(frame.loc[pd.Timestamp("2026-04-04 10:00"), "daily_mean_demand_lag_3d"])
    assert not np.isnan(frame.loc[pd.Timestamp("2026-04-05 10:00"), "daily_mean_demand_lag_3d"])


def test_to_hourly_series_fills_missing_hours_with_nan():
    hourly = pd.DataFrame(
        {
            "hour_start": pd.to_datetime(["2026-01-01 00:00", "2026-01-01 03:00"]),
            "residual_demand_mw": [1.0, 2.0],
        }
    )
    series = to_hourly_series(hourly, "residual_demand_mw")
    assert len(series) == 4
    assert series.isna().sum() == 2


def test_calendar_features_flag_south_african_public_holidays():
    frame = pd.DataFrame({"ts": pd.to_datetime(["2026-04-27 08:00", "2026-04-28 08:00"])})
    out = add_calendar_features(frame, "ts")
    assert out["is_public_holiday"].tolist() == [1, 0]  # Freedom Day
    assert out["day_of_week"].tolist() == [0, 1]


def daily_mart(rows: int, shedding_days: set[int]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "date_day": pd.date_range("2023-01-01", periods=rows, freq="D"),
            "had_load_shedding": [i in shedding_days for i in range(rows)],
            "load_shedding_hours": [10 if i in shedding_days else 0 for i in range(rows)],
            "hours_with_supply": [24] * rows,
            "avg_unplanned_outage_mw": [15000.0] * rows,
            "peak_residual_demand_mw": [27000.0] * rows,
        }
    )


def test_load_shedding_features_are_lagged_three_days():
    frame = build_load_shedding_frame(daily_mart(12, shedding_days={7})).set_index("date_day")

    assert frame.loc["2023-01-08", "had_load_shedding"] == 1.0  # the label itself
    assert frame.loc["2023-01-08", "had_load_shedding_lag_3d"] == 0.0  # not leaked
    assert frame.loc["2023-01-10", "load_shedding_hours_last_7d"] == 0  # still not visible
    assert frame.loc["2023-01-11", "had_load_shedding_lag_3d"] == 1.0
    assert frame.loc["2023-01-11", "load_shedding_hours_last_7d"] == 10


def test_load_shedding_frame_can_extend_to_a_future_day():
    frame = build_load_shedding_frame(daily_mart(10, set()), until=date(2023, 1, 12))
    last = frame.iloc[-1]
    assert last["date_day"] == pd.Timestamp("2023-01-12")
    assert np.isnan(last["had_load_shedding"])
    assert last["load_shedding_hours_last_7d"] == 0


def test_days_with_partial_supply_data_have_no_label():
    mart = daily_mart(5, set())
    mart.loc[2, "hours_with_supply"] = 12
    frame = build_load_shedding_frame(mart)
    assert np.isnan(frame.loc[2, "had_load_shedding"])
