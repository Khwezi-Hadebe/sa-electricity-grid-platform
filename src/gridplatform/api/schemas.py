"""Response models: the API's public contract with the React front end."""

from datetime import date, datetime

from pydantic import BaseModel, Field


class HourlyDemand(BaseModel):
    hour_start: datetime
    demand_mw: float


class TomorrowForecast(BaseModel):
    forecast_date: date
    is_for_tomorrow: bool = Field(
        description="False when the newest saved forecast is for another day (stale data)."
    )
    load_shedding_probability: float = Field(ge=0, le=1)
    will_load_shed: bool
    answer: str = Field(description="Plain-language answer for the front end.")
    peak_demand_mw: float
    latest_data_hour: datetime
    generated_at: datetime
    hourly_demand: list[HourlyDemand]


class DailyHistory(BaseModel):
    date_day: date
    peak_residual_demand_mw: float | None
    avg_unplanned_outage_mw: float | None
    load_shedding_hours: int | None
    max_estimated_stage: int | None
    has_supply_data: bool


class Health(BaseModel):
    status: str
    database: str
