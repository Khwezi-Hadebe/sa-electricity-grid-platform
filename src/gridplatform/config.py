"""Runtime configuration, read from environment variables (and a local .env file)."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """All settings in one place. Every value can be overridden with an env var."""

    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")

    # Source
    eskom_base_url: str = "https://www.eskom.co.za/dataportal"
    http_timeout_seconds: int = 60
    http_pause_seconds: float = 0.3  # be polite to Eskom's web server during backfills

    # Raw landing zone ("data lake"). Local folder always; S3 when a bucket is set.
    raw_data_dir: Path = PROJECT_ROOT / "data" / "raw"
    s3_bucket: str | None = None
    s3_prefix: str = "raw/eskom"
    aws_region: str = "af-south-1"

    # Local warehouse (PostgreSQL stands in for Snowflake when running locally)
    database_url: str = "postgresql+psycopg://localhost:5432/sa_electricity_grid_platform"

    # Model artefacts
    models_dir: Path = PROJECT_ROOT / "models"


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
