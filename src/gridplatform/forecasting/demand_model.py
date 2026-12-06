"""Day-ahead hourly demand forecast (residual demand, MW).

Model: scikit-learn's HistGradientBoostingRegressor on calendar and lagged-demand
features. It predicts the *change* from the same hour three days earlier rather than
the demand level. Residual demand has drifted down since 2022 (more private solar
and wind), and tree models can't extrapolate to levels they haven't seen; the
change is stable across years. Predicting the level was tried first and was worse
than the naive baselines.

Every comparison is made on the same hours, against:

* persistence: the same hour three days earlier (the newest complete day);
* seasonal naive: the same hour one week earlier;
* Eskom's own published forecast (made closer to the hour, so a tough benchmark).
"""

from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from gridplatform.forecasting.features import DEMAND_FEATURES, build_demand_frame

TARGET = "demand_mw"
ANCHOR = "demand_same_hour_lag_3d"  # the model predicts demand minus this value


@dataclass(frozen=True)
class ForecastScore:
    name: str
    mae_mw: float
    mape_pct: float
    hours: int


@dataclass(frozen=True)
class Comparison:
    """The model and one baseline, scored on exactly the same hours."""

    baseline: str
    hours: int
    model: ForecastScore
    baseline_score: ForecastScore


def score(name: str, actual: pd.Series, predicted: pd.Series) -> ForecastScore:
    """Mean absolute error (MW) and mean absolute percentage error, on rows with both."""
    mask = actual.notna() & predicted.notna()
    error = (actual[mask] - predicted[mask]).abs()
    return ForecastScore(
        name=name,
        mae_mw=float(error.mean()),
        mape_pct=float((error / actual[mask]).mean() * 100),
        hours=int(mask.sum()),
    )


def training_rows(frame: pd.DataFrame) -> pd.DataFrame:
    """Rows usable for training: a known target and the anchor lag."""
    return frame.dropna(subset=[TARGET, ANCHOR])


def train(frame: pd.DataFrame) -> HistGradientBoostingRegressor:
    """Fit the model on the change from the anchor. Other NaN features are fine."""
    rows = training_rows(frame)
    model = HistGradientBoostingRegressor(
        max_iter=200, learning_rate=0.05, max_leaf_nodes=15, random_state=42
    )
    model.fit(rows[DEMAND_FEATURES], rows[TARGET] - rows[ANCHOR])
    return model


def predict(model: HistGradientBoostingRegressor, frame: pd.DataFrame) -> pd.Series:
    change = model.predict(frame[DEMAND_FEATURES])
    return pd.Series(frame[ANCHOR].to_numpy() + change, index=frame.index)


def evaluate(
    model: HistGradientBoostingRegressor, test: pd.DataFrame, eskom_forecast: pd.Series
) -> list[Comparison]:
    """Compare the model with each baseline on the hours where that baseline exists.

    ``eskom_forecast`` is indexed by hour_start.
    """
    rows = training_rows(test)
    actual = rows[TARGET]
    ours = predict(model, rows)
    baselines = {
        "Persistence (same hour 3 days earlier)": rows[ANCHOR],
        "Seasonal naive (same hour 1 week earlier)": rows["demand_same_hour_lag_7d"],
        "Eskom's own forecast": eskom_forecast.reindex(rows["hour_start"]).set_axis(rows.index),
    }
    comparisons = []
    for name, baseline in baselines.items():
        mask = baseline.notna()
        comparisons.append(
            Comparison(
                baseline=name,
                hours=int(mask.sum()),
                model=score("This project", actual[mask], ours[mask]),
                baseline_score=score(name, actual[mask], baseline[mask]),
            )
        )
    return comparisons


def forecast_day(
    model: HistGradientBoostingRegressor, demand: pd.Series, target_date: date
) -> pd.DataFrame:
    """Forecast the 24 hours of ``target_date`` from the hourly demand history.

    Returns columns ``hour_start`` and ``demand_mw``.
    """
    hours = pd.date_range(pd.Timestamp(target_date), periods=24, freq="h")
    extended = demand.reindex(pd.date_range(demand.index.min(), hours[-1], freq="h"))
    frame = build_demand_frame(extended)
    day = frame[frame["hour_start"].isin(hours)]
    if day[ANCHOR].isna().any():
        raise ValueError(
            f"Not enough recent demand data to forecast {target_date}: "
            f"need every hour of {target_date - pd.Timedelta(days=2)}"
        )
    return pd.DataFrame(
        {"hour_start": day["hour_start"].to_numpy(), "demand_mw": np.round(predict(model, day), 1)}
    )
