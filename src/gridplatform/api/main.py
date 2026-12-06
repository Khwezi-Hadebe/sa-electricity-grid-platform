"""FastAPI app: "Will there be load-shedding tomorrow?"

Run locally with ``make api`` (uvicorn on http://localhost:8000, docs at /docs).
"""

from datetime import datetime, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from gridplatform.api.repository import ForecastRepository, PostgresForecastRepository
from gridplatform.api.schemas import DailyHistory, Health, HourlyDemand, TomorrowForecast
from gridplatform.config import get_settings
from gridplatform.warehouse.db import get_engine

SAST = ZoneInfo("Africa/Johannesburg")


@lru_cache
def get_repository() -> ForecastRepository:
    return PostgresForecastRepository(get_engine(get_settings()))


def answer_text(probability: float, will_load_shed: bool) -> str:
    """Turn a probability into the sentence shown on the front end."""
    if will_load_shed:
        return f"Likely. The model gives load-shedding a {probability:.0%} chance."
    if probability >= 0.2:
        return f"Possible but not expected ({probability:.0%} chance)."
    return f"Unlikely. The model gives load-shedding a {probability:.0%} chance."


def create_app() -> FastAPI:
    app = FastAPI(
        title="SA Electricity Grid Platform API",
        version="1.0.0",
        description="Load-shedding and demand forecasts built on Eskom Data Portal data.",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173"],
        allow_methods=["GET"],
        allow_headers=["*"],
    )

    @app.get("/health", response_model=Health)
    def health(repo: ForecastRepository = Depends(get_repository)) -> Health:
        return Health(status="ok", database="up" if repo.ping() else "down")

    @app.get("/api/forecast/tomorrow", response_model=TomorrowForecast)
    def forecast_tomorrow(repo: ForecastRepository = Depends(get_repository)) -> TomorrowForecast:
        forecast = repo.latest_forecast()
        if forecast is None:
            raise HTTPException(404, "No forecast yet. Run 'make predict'.")
        tomorrow = datetime.now(SAST).date() + timedelta(days=1)
        return TomorrowForecast(
            **forecast,
            is_for_tomorrow=forecast["forecast_date"] == tomorrow,
            answer=answer_text(forecast["load_shedding_probability"], forecast["will_load_shed"]),
            hourly_demand=[
                HourlyDemand(**row) for row in repo.hourly_forecast(forecast["forecast_date"])
            ],
        )

    @app.get("/api/history", response_model=list[DailyHistory])
    def history(
        days: int = Query(30, ge=1, le=365),
        repo: ForecastRepository = Depends(get_repository),
    ) -> list[DailyHistory]:
        rows = repo.daily_history(days)
        return [DailyHistory(**row) for row in reversed(rows)]

    return app


app = create_app()
