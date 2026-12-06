"""Daily Eskom pipeline: ingest -> land in S3 -> load warehouse -> dbt build -> forecast.

The tasks are thin wrappers around functions in the ``gridplatform`` package, so
the same code runs from the Makefile, from tests and from Airflow.

Set ``WAREHOUSE=snowflake`` in the Airflow environment to load Snowflake with
COPY INTO from the S3 stage instead of loading the local PostgreSQL warehouse.
"""

import os
from datetime import datetime, timedelta
from pathlib import Path

from airflow.sdk import dag, task

PROJECT_DIR = Path(os.environ.get("GRID_PROJECT_DIR", Path(__file__).resolve().parents[2]))
DBT_DIR = PROJECT_DIR / "dbt"
DATASETS = ["station_build_up", "system_demand", "unplanned_outages"]

default_args = {
    "owner": "ziyanda",
    "retries": 2,
    "retry_delay": timedelta(minutes=15),
}


@dag(
    dag_id="eskom_grid_daily",
    description="Ingest Eskom Data Portal files, model them with dbt, forecast tomorrow",
    schedule="0 7 * * *",  # 07:00 UTC = 09:00 SAST, after Eskom's morning publish
    start_date=datetime(2026, 1, 1),
    catchup=False,  # the portal only serves the latest snapshot, so backfills use the CLI
    default_args=default_args,
    tags=["eskom", "portfolio"],
)
def eskom_grid_daily():
    @task
    def ingest(dataset_name: str) -> dict:
        """Download the latest snapshot to the raw store (local folder + S3 if configured)."""
        from gridplatform.config import get_settings
        from gridplatform.ingestion.datasets import get_dataset
        from gridplatform.ingestion.ingest import ingest_latest

        result = ingest_latest(get_dataset(dataset_name), get_settings())
        return {"dataset": result.dataset, "downloaded": result.downloaded}

    @task
    def load_warehouse() -> None:
        """Load new snapshots into the warehouse's raw layer."""
        from gridplatform.config import get_settings
        from gridplatform.ingestion.datasets import ALL_DATASETS

        settings = get_settings()
        if os.environ.get("WAREHOUSE", "postgres") == "snowflake":
            from gridplatform.warehouse.snowflake_loader import copy_into_snowflake

            copy_into_snowflake()
        else:
            from gridplatform.warehouse.loader import load_raw_files

            for dataset in ALL_DATASETS:
                load_raw_files(dataset, settings)

    @task.bash(cwd=str(DBT_DIR))
    def dbt_build() -> str:
        """Run dbt models and tests. DBT_TARGET picks PostgreSQL (local) or Snowflake."""
        return "dbt build --profiles-dir ."

    @task
    def forecast_tomorrow() -> dict:
        from gridplatform.config import get_settings
        from gridplatform.forecasting.pipeline import predict_tomorrow

        forecast = predict_tomorrow(get_settings())
        return {
            "forecast_date": forecast.forecast_date.isoformat(),
            "load_shedding_probability": forecast.load_shedding_probability,
        }

    ingested = ingest.expand(dataset_name=DATASETS)
    ingested >> load_warehouse() >> dbt_build() >> forecast_tomorrow()


@dag(
    dag_id="eskom_grid_weekly_retrain",
    description="Retrain the demand and load-shedding models on all history",
    schedule="0 5 * * 1",  # Mondays, before the daily run
    start_date=datetime(2026, 1, 1),
    catchup=False,
    default_args=default_args,
    tags=["eskom", "portfolio", "ml"],
)
def eskom_grid_weekly_retrain():
    @task
    def retrain() -> str:
        from gridplatform.config import get_settings
        from gridplatform.forecasting.pipeline import train_and_evaluate

        return train_and_evaluate(get_settings()).to_markdown()

    retrain()


eskom_grid_daily()
eskom_grid_weekly_retrain()
