"""Database connection helpers for the local PostgreSQL warehouse."""

from sqlalchemy import Engine, create_engine

from gridplatform.config import Settings


def get_engine(settings: Settings) -> Engine:
    """Create a SQLAlchemy engine for the configured database."""
    return create_engine(settings.database_url, pool_pre_ping=True)
