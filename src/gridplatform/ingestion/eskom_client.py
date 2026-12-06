"""HTTP client for the Eskom Data Portal.

The download links on the portal's web pages go stale (they point at an old upload
folder), so we ask the portal's WordPress media API for the actual uploaded files
instead. Each uploaded file is a "snapshot": a rolling window of hourly values.
"""

import logging
import re
import time
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime

import requests

from gridplatform.ingestion.datasets import Dataset

logger = logging.getLogger(__name__)

PAGE_SIZE = 100
USER_AGENT = "sa-electricity-grid-platform/1.0 (portfolio project; data pulled for analysis)"


@dataclass(frozen=True)
class Snapshot:
    """One published copy of an Eskom file."""

    dataset: str
    url: str
    published_at: datetime

    @property
    def file_name(self) -> str:
        return self.url.rsplit("/", 1)[-1]

    @property
    def snapshot_id(self) -> str:
        """Unique, sortable id, e.g. ``20221103T061049_Station_Build_Up-12``."""
        stem = self.file_name.removesuffix(".csv")
        return f"{self.published_at:%Y%m%dT%H%M%S}_{stem}"


def is_snapshot_of(file_name: str, dataset: Dataset) -> bool:
    """True when the file name is ``<stem>.csv`` or ``<stem>-<n>.csv``.

    The media search is a fuzzy text search, so ``Station_Build_Up`` also matches
    ``Station_Build_Up_Yesterday-3.csv``. This filter keeps only the exact dataset.
    """
    pattern = rf"^{re.escape(dataset.file_stem)}(-\d+)?\.csv$"
    return re.match(pattern, file_name) is not None


class EskomClient:
    """Lists and downloads Eskom Data Portal snapshots."""

    def __init__(self, base_url: str, timeout_seconds: int = 60, pause_seconds: float = 0.0):
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_seconds
        self._pause = pause_seconds
        self._session = requests.Session()
        self._session.headers["User-Agent"] = USER_AGENT

    def list_snapshots(self, dataset: Dataset, since: datetime | None = None) -> list[Snapshot]:
        """Return every archived snapshot of a dataset, oldest first."""
        snapshots = [
            s for s in self._iter_media(dataset) if since is None or s.published_at > since
        ]
        return sorted(snapshots, key=lambda s: s.published_at)

    def latest_snapshot(self, dataset: Dataset) -> Snapshot:
        """Return the most recently published snapshot of a dataset."""
        params = {"search": dataset.file_stem, "per_page": 20, "orderby": "date", "order": "desc"}
        items = self._get_media_page(params)
        for snapshot in self._to_snapshots(items, dataset):
            return snapshot
        raise LookupError(f"No snapshot found for {dataset.name}")

    def download(self, snapshot: Snapshot) -> bytes:
        """Download the CSV bytes of one snapshot."""
        response = self._session.get(snapshot.url, timeout=self._timeout)
        response.raise_for_status()
        time.sleep(self._pause)
        return response.content

    def _iter_media(self, dataset: Dataset) -> Iterator[Snapshot]:
        page = 1
        while True:
            params = {
                "search": dataset.file_stem,
                "per_page": PAGE_SIZE,
                "page": page,
                "orderby": "date",
                "order": "asc",
            }
            items = self._get_media_page(params)
            yield from self._to_snapshots(items, dataset)
            if len(items) < PAGE_SIZE:
                return
            page += 1

    def _get_media_page(self, params: dict) -> list[dict]:
        url = f"{self._base_url}/wp-json/wp/v2/media"
        params = {**params, "_fields": "source_url,date"}
        response = self._session.get(url, params=params, timeout=self._timeout)
        if response.status_code == 400:  # WordPress answers 400 past the last page
            return []
        response.raise_for_status()
        time.sleep(self._pause)
        return response.json()

    @staticmethod
    def _to_snapshots(items: list[dict], dataset: Dataset) -> Iterator[Snapshot]:
        for item in items:
            url = item["source_url"]
            if is_snapshot_of(url.rsplit("/", 1)[-1], dataset):
                yield Snapshot(
                    dataset=dataset.name,
                    url=url,
                    published_at=datetime.fromisoformat(item["date"]),
                )
