"""Read model inputs from the dbt marts and write forecasts to the ``ml`` schema."""

from pathlib import Path

import pandas as pd
from sqlalchemy import Engine, text

ML_SCHEMA_SQL = Path(__file__).with_name("ml_schema.sql")


def read_hourly(engine: Engine) -> pd.DataFrame:
    query = """
        select hour_start, residual_demand_mw, eskom_residual_forecast_mw
        from analytics.fct_grid_hourly
        order by hour_start
    """
    return pd.read_sql(query, engine, parse_dates=["hour_start"])


def read_daily(engine: Engine) -> pd.DataFrame:
    query = """
        select date_day, had_load_shedding, load_shedding_hours, hours_with_supply,
               avg_unplanned_outage_mw, peak_residual_demand_mw
        from analytics.fct_grid_daily
        order by date_day
    """
    return pd.read_sql(query, engine, parse_dates=["date_day"])


def ensure_ml_schema(engine: Engine) -> None:
    with engine.begin() as conn:
        conn.exec_driver_sql(ML_SCHEMA_SQL.read_text())


def save_forecast(engine: Engine, daily_row: dict, hourly: pd.DataFrame) -> None:
    """Replace any earlier forecast for the same date with this one."""
    ensure_ml_schema(engine)
    forecast_date = daily_row["forecast_date"]
    with engine.begin() as conn:
        params = {"d": forecast_date}
        conn.execute(text("delete from ml.hourly_demand_forecast where forecast_date = :d"), params)
        conn.execute(text("delete from ml.daily_forecast where forecast_date = :d"), params)
        conn.execute(
            text(
                """
                insert into ml.daily_forecast (forecast_date, load_shedding_probability,
                    will_load_shed, peak_demand_mw, latest_data_hour, model_trained_at)
                values (:forecast_date, :load_shedding_probability, :will_load_shed,
                    :peak_demand_mw, :latest_data_hour, :model_trained_at)
                """
            ),
            daily_row,
        )
        conn.execute(
            text(
                """
                insert into ml.hourly_demand_forecast (forecast_date, hour_start, demand_mw)
                values (:forecast_date, :hour_start, :demand_mw)
                """
            ),
            [
                {"forecast_date": forecast_date, "hour_start": h, "demand_mw": float(mw)}
                for h, mw in zip(hourly["hour_start"], hourly["demand_mw"], strict=True)
            ],
        )
