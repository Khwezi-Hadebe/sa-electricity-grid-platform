"""Ingestion use cases: pull the latest snapshot (daily) or the full archive (backfill)."""

import logging
from dataclasses import dataclass

from gridplatform.config import Settings
from gridplatform.ingestion.datasets import Dataset
from gridplatform.ingestion.eskom_client import EskomClient, Snapshot
from gridplatform.ingestion.raw_store import LocalRawStore, RawStore, S3RawStore, snapshot_key

logger = logging.getLogger(__name__)


@dataclass
class IngestResult:
    dataset: str
    downloaded: int = 0
    skipped: int = 0


def build_stores(settings: Settings) -> list[RawStore]:
    """Local folder always; S3 too when ``S3_BUCKET`` is configured."""
    stores: list[RawStore] = [LocalRawStore(settings.raw_data_dir)]
    if settings.s3_bucket:
        stores.append(S3RawStore(settings.s3_bucket, settings.s3_prefix, settings.aws_region))
    return stores


def build_client(settings: Settings) -> EskomClient:
    return EskomClient(
        settings.eskom_base_url,
        timeout_seconds=settings.http_timeout_seconds,
        pause_seconds=settings.http_pause_seconds,
    )


def store_snapshots(
    client: EskomClient, stores: list[RawStore], snapshots: list[Snapshot], dataset: Dataset
) -> IngestResult:
    """Download each snapshot not already in every store, and write it to all stores."""
    result = IngestResult(dataset=dataset.name)
    for snapshot in snapshots:
        key = snapshot_key(snapshot)
        missing = [store for store in stores if not store.exists(key)]
        if not missing:
            result.skipped += 1
            continue
        content = client.download(snapshot)
        for store in missing:
            location = store.write(key, content)
            logger.info("Stored %s", location)
        result.downloaded += 1
    return result


def ingest_latest(dataset: Dataset, settings: Settings) -> IngestResult:
    """Daily run: fetch the newest snapshot of a dataset."""
    client = build_client(settings)
    snapshot = client.latest_snapshot(dataset)
    return store_snapshots(client, build_stores(settings), [snapshot], dataset)


def backfill(dataset: Dataset, settings: Settings, limit: int | None = None) -> IngestResult:
    """One-off run: fetch every archived snapshot (optionally only the newest ``limit``)."""
    client = build_client(settings)
    snapshots = client.list_snapshots(dataset)
    if limit is not None:
        snapshots = snapshots[-limit:]
    logger.info("%s: %d snapshots in the archive", dataset.name, len(snapshots))
    return store_snapshots(client, build_stores(settings), snapshots, dataset)
