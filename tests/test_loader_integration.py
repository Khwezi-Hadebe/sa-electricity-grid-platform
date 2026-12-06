"""Loader against a real PostgreSQL test database (created if missing, skipped if no server)."""

import pytest
from sqlalchemy import create_engine, text

from gridplatform.config import Settings
from gridplatform.ingestion.datasets import SYSTEM_DEMAND
from gridplatform.warehouse.loader import load_raw_files

pytestmark = pytest.mark.integration

TEST_DB = "sa_electricity_grid_platform_test"
SERVER_URL = "postgresql+psycopg://localhost:5432/postgres"

GOOD = b"DateTimeKey,Residual Demand\n2026-12-01 00:00:00,18000.5\n2026-12-01 01:00:00,17500\n"
BAD = b"DateTimeKey,Residual Demand\n2026-12-01 00:00:00,18000,5\n"  # comma decimal


@pytest.fixture
def settings(tmp_path):
    try:
        server = create_engine(SERVER_URL, isolation_level="AUTOCOMMIT")
        with server.connect() as conn:
            exists = conn.execute(
                text("select 1 from pg_database where datname = :name"), {"name": TEST_DB}
            ).scalar()
            if not exists:
                conn.execute(text(f"create database {TEST_DB}"))
    except Exception as error:  # no local server: skip rather than fail
        pytest.skip(f"PostgreSQL not available: {error}")

    url = f"postgresql+psycopg://localhost:5432/{TEST_DB}"
    with create_engine(url).begin() as conn:
        conn.execute(text("drop schema if exists raw cascade"))
    return Settings(database_url=url, raw_data_dir=tmp_path)


def write_raw(root, snapshot_id: str, content: bytes) -> None:
    folder = root / "system_demand" / "published_date=2026-12-02"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{snapshot_id}.csv").write_bytes(content)


def test_load_is_incremental_and_logs_rejections(settings):
    write_raw(settings.raw_data_dir, "20261202T060000_System_demand-1", GOOD)
    write_raw(settings.raw_data_dir, "20261202T120000_System_demand-2", BAD)

    assert load_raw_files(SYSTEM_DEMAND, settings) == 1
    assert load_raw_files(SYSTEM_DEMAND, settings) == 0  # nothing new on a re-run

    engine = create_engine(settings.database_url)
    with engine.connect() as conn:
        rows = conn.execute(text("select count(*) from raw.eskom_observations")).scalar()
        log = dict(conn.execute(text("select snapshot_id, status from raw.load_log")).all())
    assert rows == 2
    assert log == {
        "20261202T060000_System_demand-1": "loaded",
        "20261202T120000_System_demand-2": "rejected",
    }
