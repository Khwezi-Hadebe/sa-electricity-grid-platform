"""Train/evaluate and batch-predict use cases, called by the CLI and by Airflow."""

import logging
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import joblib
import pandas as pd

from gridplatform.config import Settings
from gridplatform.forecasting import demand_model, load_shedding_model
from gridplatform.forecasting.data import read_daily, read_hourly, save_forecast
from gridplatform.forecasting.features import (
    build_demand_frame,
    build_load_shedding_frame,
    to_hourly_series,
)
from gridplatform.warehouse.db import get_engine

logger = logging.getLogger(__name__)

SAST = ZoneInfo("Africa/Johannesburg")
MODEL_FILE = "forecast_models.joblib"

# Demand: train on the past, test on the most recent period.
DEMAND_TEST_START = pd.Timestamp("2026-01-01")


@dataclass
class TrainingReport:
    demand_train_hours: int
    demand_test_hours: int
    demand_comparisons: list[demand_model.Comparison]
    load_shedding_days: int
    load_shedding_scores: list[load_shedding_model.ClassifierScore]
    trained_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def to_markdown(self) -> str:
        lines = [
            f"Trained at {self.trained_at:%Y-%m-%d %H:%M} UTC.",
            "",
            f"### Demand forecast (test: hours from {DEMAND_TEST_START:%Y-%m-%d})",
            "",
            f"Training hours: {self.demand_train_hours:,}. Test hours: {self.demand_test_hours:,}.",
            "",
            "| Compared with | Hours | This project MAPE | Baseline MAPE "
            "| This project MAE (MW) | Baseline MAE (MW) |",
            "|---|---:|---:|---:|---:|---:|",
        ]
        lines += [
            f"| {c.baseline} | {c.hours:,} | {c.model.mape_pct:.1f}% | "
            f"{c.baseline_score.mape_pct:.1f}% | {c.model.mae_mw:,.0f} | "
            f"{c.baseline_score.mae_mw:,.0f} |"
            for c in self.demand_comparisons
        ]
        lines += [
            "",
            "### Load-shedding tomorrow (blocked cross-validation, one month held out at a time)",
            "",
            f"Labelled days with features: {self.load_shedding_days}.",
            "",
            "| Model | Days | Days with load-shedding | Accuracy | Precision | Recall | Brier |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
        lines += [
            f"| {s.name} | {s.days} | {s.positive_days} | {s.accuracy:.2f} | "
            f"{s.precision:.2f} | {s.recall:.2f} | {s.brier:.3f} |"
            for s in self.load_shedding_scores
        ]
        return "\n".join(lines)


def train_and_evaluate(settings: Settings) -> TrainingReport:
    """Evaluate both models, then refit them on all data and save them."""
    engine = get_engine(settings)
    hourly = read_hourly(engine)
    daily = read_daily(engine)

    demand_series = to_hourly_series(hourly, "residual_demand_mw")
    eskom_forecast = hourly.set_index("hour_start")["eskom_residual_forecast_mw"]
    demand_frame = build_demand_frame(demand_series)
    demand_train = demand_frame[demand_frame["hour_start"] < DEMAND_TEST_START]
    demand_test = demand_frame[demand_frame["hour_start"] >= DEMAND_TEST_START]
    backtest_demand = demand_model.train(demand_train)
    demand_comparisons = demand_model.evaluate(backtest_demand, demand_test, eskom_forecast)

    shedding_frame = build_load_shedding_frame(daily)
    shedding_scores = load_shedding_model.cross_validate(shedding_frame)

    report = TrainingReport(
        demand_train_hours=len(demand_model.training_rows(demand_train)),
        demand_test_hours=len(demand_model.training_rows(demand_test)),
        demand_comparisons=demand_comparisons,
        load_shedding_days=len(load_shedding_model.usable_rows(shedding_frame)),
        load_shedding_scores=shedding_scores,
    )

    # Production models use all the history we have.
    models = {
        "demand": demand_model.train(demand_frame),
        "load_shedding": load_shedding_model.train(shedding_frame),
        "trained_at": report.trained_at,
    }
    settings.models_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(models, settings.models_dir / MODEL_FILE)
    logger.info("Saved models to %s", settings.models_dir / MODEL_FILE)
    return report


@dataclass(frozen=True)
class DailyForecast:
    forecast_date: date
    load_shedding_probability: float
    peak_demand_mw: float


def tomorrow_in_south_africa() -> date:
    return datetime.now(SAST).date() + timedelta(days=1)


def load_models(models_dir: Path) -> dict:
    path = models_dir / MODEL_FILE
    if not path.exists():
        raise FileNotFoundError(f"{path} not found. Run 'make train' first.")
    return joblib.load(path)


def predict_tomorrow(settings: Settings, target_date: date | None = None) -> DailyForecast:
    """Forecast one day (default: tomorrow in SAST) and save it to the ``ml`` schema."""
    target_date = target_date or tomorrow_in_south_africa()
    models = load_models(settings.models_dir)
    engine = get_engine(settings)
    hourly = read_hourly(engine)
    daily = read_daily(engine)

    actual_demand = hourly.dropna(subset=["residual_demand_mw"])
    demand_series = to_hourly_series(actual_demand, "residual_demand_mw")
    hourly_forecast = demand_model.forecast_day(models["demand"], demand_series, target_date)

    shedding_frame = build_load_shedding_frame(daily, until=target_date)
    target_row = shedding_frame[shedding_frame["date_day"] == pd.Timestamp(target_date)]
    probability = float(
        load_shedding_model.predict_probability(models["load_shedding"], target_row).iloc[0]
    )

    forecast = DailyForecast(
        forecast_date=target_date,
        load_shedding_probability=round(probability, 4),
        peak_demand_mw=float(hourly_forecast["demand_mw"].max()),
    )
    save_forecast(
        engine,
        {
            "forecast_date": forecast.forecast_date,
            "load_shedding_probability": forecast.load_shedding_probability,
            "will_load_shed": probability >= load_shedding_model.DECISION_THRESHOLD,
            "peak_demand_mw": forecast.peak_demand_mw,
            "latest_data_hour": actual_demand["hour_start"].max().to_pydatetime(),
            "model_trained_at": models["trained_at"],
        },
        hourly_forecast,
    )
    return forecast
