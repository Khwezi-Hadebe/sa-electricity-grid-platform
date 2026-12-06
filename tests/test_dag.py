"""The DAGs must import cleanly. Skipped unless Airflow is installed (make airflow-setup)."""

from pathlib import Path

import pytest

pytest.importorskip("airflow")

DAG_FOLDER = Path(__file__).resolve().parents[1] / "airflow" / "dags"


def test_dags_import_without_errors_and_have_expected_tasks():
    from airflow.dag_processing.dagbag import DagBag

    bag = DagBag(dag_folder=str(DAG_FOLDER))
    assert bag.import_errors == {}
    daily = bag.dags["eskom_grid_daily"]
    assert {t.task_id for t in daily.tasks} == {
        "ingest",
        "load_warehouse",
        "dbt_build",
        "forecast_tomorrow",
    }
    assert daily.get_task("dbt_build").downstream_task_ids == {"forecast_tomorrow"}
