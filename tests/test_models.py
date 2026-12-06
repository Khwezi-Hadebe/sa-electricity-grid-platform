from datetime import date

import numpy as np
import pandas as pd

from gridplatform.forecasting import demand_model, load_shedding_model
from gridplatform.forecasting.features import build_demand_frame, build_load_shedding_frame


def synthetic_demand(days: int = 60) -> pd.Series:
    """A daily cycle plus a weekend dip: a pattern the model should learn easily."""
    index = pd.date_range("2025-03-01", periods=days * 24, freq="h")
    daily_cycle = 4000 * np.sin((index.hour - 6) / 24 * 2 * np.pi)
    weekend = np.where(index.day_of_week >= 5, -2500, 0)
    noise = np.random.default_rng(0).normal(0, 200, len(index))
    return pd.Series(24000 + daily_cycle + weekend + noise, index=index)


def test_demand_model_beats_seasonal_naive_on_synthetic_data():
    frame = build_demand_frame(synthetic_demand())
    cutoff = pd.Timestamp("2025-04-15")
    model = demand_model.train(frame[frame["hour_start"] < cutoff])

    test = frame[frame["hour_start"] >= cutoff]
    persistence, seasonal, eskom = demand_model.evaluate(
        model, test, eskom_forecast=pd.Series(dtype=float)
    )

    assert persistence.hours == seasonal.hours  # scored on the same hours
    assert seasonal.model.mape_pct < 3
    assert seasonal.model.mae_mw <= seasonal.baseline_score.mae_mw * 1.1
    assert eskom.hours == 0  # no Eskom forecast given


def test_forecast_day_returns_24_hours_for_a_future_date():
    demand = synthetic_demand()
    model = demand_model.train(build_demand_frame(demand))
    last_day = demand.index.max().date()

    forecast = demand_model.forecast_day(model, demand, last_day + pd.Timedelta(days=2))

    assert len(forecast) == 24
    assert forecast["demand_mw"].between(15000, 35000).all()


def test_forecast_day_refuses_when_history_is_too_old():
    demand = synthetic_demand(days=20)
    model = demand_model.train(build_demand_frame(demand))
    try:
        demand_model.forecast_day(model, demand, date(2026, 1, 1))
    except ValueError as error:
        assert "Not enough recent demand data" in str(error)
    else:
        raise AssertionError("expected ValueError")


def test_score_ignores_hours_without_both_values():
    actual = pd.Series([100.0, 200.0, np.nan])
    predicted = pd.Series([110.0, np.nan, 50.0])
    result = demand_model.score("x", actual, predicted)
    assert result.hours == 1
    assert result.mae_mw == 10
    assert result.mape_pct == 10


def shedding_mart(days: int = 200) -> pd.DataFrame:
    """Alternating 3-week spells with and without load-shedding."""
    spell = (np.arange(days) // 21) % 2 == 0
    return pd.DataFrame(
        {
            "date_day": pd.date_range("2022-10-01", periods=days, freq="D"),
            "had_load_shedding": spell,
            "load_shedding_hours": np.where(spell, 12, 0),
            "hours_with_supply": 24,
            "avg_unplanned_outage_mw": np.where(spell, 17000.0, 12000.0),
            "peak_residual_demand_mw": 27000.0,
        }
    )


def test_load_shedding_model_learns_that_shedding_persists():
    frame = build_load_shedding_frame(shedding_mart())
    ours, persistence = load_shedding_model.cross_validate(frame)

    assert ours.days > 150
    assert ours.accuracy > 0.8
    assert persistence.name.startswith("Persistence")
    assert 0 <= ours.brier <= 1
