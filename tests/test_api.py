from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from gridplatform.api.main import answer_text, create_app, get_repository


class FakeRepository:
    def __init__(self, forecast: dict | None):
        self._forecast = forecast

    def latest_forecast(self):
        return self._forecast

    def hourly_forecast(self, forecast_date):
        start = datetime.combine(forecast_date, datetime.min.time())
        return [
            {"hour_start": start + timedelta(hours=h), "demand_mw": 20000.0 + h} for h in range(24)
        ]

    def daily_history(self, days):
        rows = [
            {
                "date_day": date(2026, 12, 2) - timedelta(days=i),
                "peak_residual_demand_mw": 25000.0,
                "avg_unplanned_outage_mw": 11000.0,
                "load_shedding_hours": 0,
                "max_estimated_stage": 0,
                "has_supply_data": True,
            }
            for i in range(days)
        ]
        return rows  # newest first, like the SQL

    def ping(self):
        return True


FORECAST = {
    "forecast_date": date(2026, 12, 7),
    "load_shedding_probability": 0.08,
    "will_load_shed": False,
    "peak_demand_mw": 24277.0,
    "latest_data_hour": datetime(2026, 12, 6, 11),
    "generated_at": datetime(2026, 12, 6, 12, 30),
}


def client_with(forecast):
    app = create_app()
    app.dependency_overrides[get_repository] = lambda: FakeRepository(forecast)
    return TestClient(app)


def test_health():
    response = client_with(FORECAST).get("/health")
    assert response.json() == {"status": "ok", "database": "up"}


def test_forecast_tomorrow_returns_answer_and_hourly_demand():
    response = client_with(FORECAST).get("/api/forecast/tomorrow")
    body = response.json()

    assert response.status_code == 200
    assert body["forecast_date"] == "2026-12-07"
    assert body["answer"].startswith("Unlikely")
    assert len(body["hourly_demand"]) == 24
    assert isinstance(body["is_for_tomorrow"], bool)


def test_forecast_tomorrow_404_when_nothing_predicted_yet():
    response = client_with(None).get("/api/forecast/tomorrow")
    assert response.status_code == 404


def test_history_is_oldest_first_and_validates_days():
    client = client_with(FORECAST)
    body = client.get("/api/history?days=3").json()
    assert [row["date_day"] for row in body] == ["2026-11-30", "2026-12-01", "2026-12-02"]
    assert client.get("/api/history?days=0").status_code == 422


@pytest.mark.parametrize(
    ("probability", "will_shed", "starts_with"),
    [(0.9, True, "Likely"), (0.3, False, "Possible"), (0.05, False, "Unlikely")],
)
def test_answer_text(probability, will_shed, starts_with):
    assert answer_text(probability, will_shed).startswith(starts_with)
