"""Turn one raw Eskom CSV snapshot into tidy long-format rows.

Long format (one row per hour per metric) keeps the warehouse load stable when
Eskom adds, drops or renames a column: new metrics simply appear as new values in
the ``metric`` column, and dbt decides which metrics to use.
"""

import io
import re
from datetime import datetime

import pandas as pd

from gridplatform.ingestion.datasets import Dataset

LONG_COLUMNS = ["dataset", "snapshot_id", "published_at", "hour_start", "metric", "value"]

# Columns that repeat the timestamp in a second format, not a measurement
_IGNORED_COLUMNS = {"date_time_hour_beginning"}


def to_snake_case(name: str) -> str:
    """``'Manual Load Reduction(MLR)'`` -> ``'manual_load_reduction_mlr'``."""
    name = re.sub(r"[^0-9a-zA-Z]+", "_", name.strip())
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
    return name.strip("_").lower()


def published_at_from_snapshot_id(snapshot_id: str) -> datetime:
    """``'20221103T061049_Station_Build_Up-12'`` -> ``datetime(2022, 11, 3, 6, 10, 49)``."""
    return datetime.strptime(snapshot_id.split("_", 1)[0], "%Y%m%dT%H%M%S")


class MalformedSnapshotError(ValueError):
    """The file can't be parsed without guessing, so it is rejected."""


def read_eskom_csv(content: bytes) -> pd.DataFrame:
    """Read an Eskom CSV, coping with the two formats seen in the archive.

    * Most files: comma-separated, dot as decimal point.
    * Some 2022 files: semicolon-separated, comma as decimal point (European locale).

    A few 2022 files are comma-separated *and* use a comma as decimal point, so
    ``20949,957`` could be one number or two. Rows in those files have more fields
    than the header. They are rejected rather than guessed at; overlapping snapshots
    published a few hours later cover the same hours.
    """
    text = content.decode("utf-8-sig")
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        raise MalformedSnapshotError("empty file")

    if ";" in lines[0]:
        return pd.read_csv(io.StringIO(text), sep=";", decimal=",")

    expected = lines[0].count(",")
    bad_rows = sum(1 for line in lines[1:] if line.count(",") != expected)
    if bad_rows:
        raise MalformedSnapshotError(
            f"{bad_rows} rows have a different number of fields than the header "
            "(likely comma decimal separators)"
        )
    return pd.read_csv(io.StringIO(text))


def parse_snapshot(content: bytes, dataset: Dataset, snapshot_id: str) -> pd.DataFrame:
    """Parse a snapshot CSV into long format with columns ``LONG_COLUMNS``.

    Empty cells (e.g. forecast columns for hours that already happened) are dropped.
    Non-numeric values are treated as missing.
    """
    wide = read_eskom_csv(content)
    if dataset.timestamp_column not in wide.columns:
        raise MalformedSnapshotError(
            f"{snapshot_id}: expected column {dataset.timestamp_column!r}, got {list(wide.columns)}"
        )

    hour_start = pd.to_datetime(wide.pop(dataset.timestamp_column), errors="coerce")
    wide.columns = [to_snake_case(c) for c in wide.columns]
    wide = wide.drop(columns=[c for c in wide.columns if c in _IGNORED_COLUMNS])
    wide = wide.apply(pd.to_numeric, errors="coerce")
    wide.insert(0, "hour_start", hour_start)

    long = wide.melt(id_vars="hour_start", var_name="metric", value_name="value")
    long = long.dropna(subset=["hour_start", "value"])
    long["value"] = long["value"].round(3)
    long.insert(0, "published_at", published_at_from_snapshot_id(snapshot_id))
    long.insert(0, "snapshot_id", snapshot_id)
    long.insert(0, "dataset", dataset.name)
    return long[LONG_COLUMNS].reset_index(drop=True)
