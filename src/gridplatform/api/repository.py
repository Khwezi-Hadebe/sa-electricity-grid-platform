"""Data access for the API. The routes depend on the ``ForecastRepository`` protocol,
so tests can swap in an in-memory fake without a database."""

from typing import Protocol

from sqlalchemy import Engine, text


class ForecastRepository(Protocol):
    def latest_forecast(self) -> dict | None: ...

    def hourly_forecast(self, forecast_date) -> list[dict]: ...

    def daily_history(self, days: int) -> list[dict]: ...

    def ping(self) -> bool: ...


class PostgresForecastRepository:
    """Reads forecasts from ``ml.*`` and history from ``analytics.fct_grid_daily``."""

    def __init__(self, engine: Engine):
        self._engine = engine

    def _fetch(self, sql: str, **params) -> list[dict]:
        with self._engine.connect() as conn:
            return [dict(row._mapping) for row in conn.execute(text(sql), params)]

    def latest_forecast(self) -> dict | None:
        rows = self._fetch(
            """
            select forecast_date, load_shedding_probability, will_load_shed, peak_demand_mw,
                   latest_data_hour, generated_at
            from ml.daily_forecast
            order by forecast_date desc
            limit 1
            """
        )
        return rows[0] if rows else None

    def hourly_forecast(self, forecast_date) -> list[dict]:
        return self._fetch(
            """
            select hour_start, demand_mw
            from ml.hourly_demand_forecast
            where forecast_date = :forecast_date
            order by hour_start
            """,
            forecast_date=forecast_date,
        )

    def daily_history(self, days: int) -> list[dict]:
        return self._fetch(
            """
            select date_day, peak_residual_demand_mw, avg_unplanned_outage_mw,
                   case when hours_with_supply = 24 then load_shedding_hours end
                       as load_shedding_hours,
                   case when hours_with_supply = 24 then max_estimated_stage end
                       as max_estimated_stage,
                   hours_with_supply = 24 as has_supply_data
            from analytics.fct_grid_daily
            order by date_day desc
            limit :days
            """,
            days=days,
        )

    def ping(self) -> bool:
        try:
            self._fetch("select 1 as ok")
            return True
        except Exception:
            return False
