"""Cloud path: load new S3 files into Snowflake with COPY INTO.

Snowflake reads the raw CSVs straight from S3 through an external stage (created by
``snowflake/01_setup.sql``). COPY INTO remembers which files it has loaded, so
re-running this is safe. ``raw.eskom_observations`` is then a view over the three
landing tables (``snowflake/03_observations_view.sql``), in the same long format as
the local PostgreSQL warehouse, so the dbt models are identical in both.

Needs ``pip install -e ".[snowflake]"`` and SNOWFLAKE_* variables (see .env.example).
Not run in this repository's tests: it needs a Snowflake account.
"""

import logging
import os
from pathlib import Path

from gridplatform.config import PROJECT_ROOT

logger = logging.getLogger(__name__)

COPY_SQL = PROJECT_ROOT / "snowflake" / "02_copy_into.sql"


def _statements(sql_file: Path) -> list[str]:
    """Split a SQL file into statements, dropping comment-only chunks."""
    chunks = [chunk.strip() for chunk in sql_file.read_text().split(";")]
    return [
        chunk
        for chunk in chunks
        if any(line.strip() and not line.strip().startswith("--") for line in chunk.splitlines())
    ]


def copy_into_snowflake() -> None:
    import snowflake.connector  # optional dependency

    connection = snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        role=os.environ.get("SNOWFLAKE_ROLE", "LOADER"),
        warehouse=os.environ.get("SNOWFLAKE_WAREHOUSE", "GRID_WH"),
        database=os.environ.get("SNOWFLAKE_DATABASE", "GRID"),
    )
    try:
        with connection.cursor() as cursor:
            for statement in _statements(COPY_SQL):
                cursor.execute(statement)
                logger.info("Snowflake: %s", cursor.fetchall())
    finally:
        connection.close()
