"""Load raw snapshot files into ``raw.eskom_observations`` in PostgreSQL.

The load is incremental and idempotent: ``raw.load_log`` records every snapshot
that has been processed (loaded or rejected), and each snapshot is written in a
single transaction, so a re-run never duplicates rows.
"""

import logging
from pathlib import Path

import pandas as pd
from sqlalchemy import Engine, text

from gridplatform.config import Settings
from gridplatform.ingestion.datasets import Dataset
from gridplatform.ingestion.parse import LONG_COLUMNS, MalformedSnapshotError, parse_snapshot
from gridplatform.ingestion.raw_store import LocalRawStore
from gridplatform.warehouse.db import get_engine

logger = logging.getLogger(__name__)

SCHEMA_SQL = Path(__file__).with_name("raw_schema.sql")

_LOG_SQL = """
    insert into raw.load_log (snapshot_id, dataset, status, row_count, error)
    values (%s, %s, %s, %s, %s)
    on conflict (snapshot_id) do update
    set status = excluded.status, row_count = excluded.row_count,
        error = excluded.error, loaded_at = now()
"""


def ensure_raw_schema(engine: Engine) -> None:
    """Create the raw schema and tables if they don't exist."""
    with engine.begin() as conn:
        conn.exec_driver_sql(SCHEMA_SQL.read_text())


def processed_snapshot_ids(engine: Engine, dataset: Dataset) -> set[str]:
    """Snapshot ids already loaded or rejected for this dataset."""
    with engine.connect() as conn:
        rows = conn.execute(
            text("select snapshot_id from raw.load_log where dataset = :dataset"),
            {"dataset": dataset.name},
        )
        return {row.snapshot_id for row in rows}


def write_snapshot(engine: Engine, frame: pd.DataFrame, dataset: Dataset, snapshot_id: str) -> None:
    """Replace one snapshot's rows and log it, in one transaction, using COPY."""
    raw_conn = engine.raw_connection()
    try:
        with raw_conn.cursor() as cur:
            cur.execute("delete from raw.eskom_observations where snapshot_id = %s", (snapshot_id,))
            columns = ", ".join(LONG_COLUMNS)
            with cur.copy(f"copy raw.eskom_observations ({columns}) from stdin") as copy:
                for row in frame.itertuples(index=False):
                    copy.write_row(row)
            cur.execute(_LOG_SQL, (snapshot_id, dataset.name, "loaded", len(frame), None))
        raw_conn.commit()
    except Exception:
        raw_conn.rollback()
        raise
    finally:
        raw_conn.close()


def log_rejection(engine: Engine, dataset: Dataset, snapshot_id: str, reason: str) -> None:
    raw_conn = engine.raw_connection()
    try:
        with raw_conn.cursor() as cur:
            cur.execute(_LOG_SQL, (snapshot_id, dataset.name, "rejected", 0, reason))
        raw_conn.commit()
    finally:
        raw_conn.close()


def load_raw_files(dataset: Dataset, settings: Settings) -> int:
    """Load every local raw file of a dataset that hasn't been processed yet.

    Returns the number of snapshots loaded. Malformed snapshots are logged as
    rejected (with the reason) and not retried.
    """
    engine = get_engine(settings)
    ensure_raw_schema(engine)
    store = LocalRawStore(settings.raw_data_dir)
    already_processed = processed_snapshot_ids(engine, dataset)

    loaded = rejected = 0
    for key in store.list_keys(dataset.name):
        snapshot_id = Path(key).stem
        if snapshot_id in already_processed:
            continue
        try:
            frame = parse_snapshot((store.root / key).read_bytes(), dataset, snapshot_id)
        except MalformedSnapshotError as error:
            logger.warning("Rejected %s: %s", snapshot_id, error)
            log_rejection(engine, dataset, snapshot_id, str(error))
            rejected += 1
            continue
        write_snapshot(engine, frame, dataset, snapshot_id)
        loaded += 1
    logger.info("%s: loaded %d, rejected %d snapshots", dataset.name, loaded, rejected)
    return loaded
