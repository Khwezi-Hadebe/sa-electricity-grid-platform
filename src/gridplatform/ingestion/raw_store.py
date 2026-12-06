"""The raw landing zone: unchanged Eskom CSV files, one file per snapshot.

Locally this is a folder (``data/raw``). In the cloud set-up it is an S3 bucket with
the same key layout, which Snowflake reads through an external stage.

Key layout: ``<dataset>/published_date=YYYY-MM-DD/<snapshot_id>.csv``
"""

from pathlib import Path
from typing import Protocol

from gridplatform.ingestion.eskom_client import Snapshot


def snapshot_key(snapshot: Snapshot) -> str:
    """Return the storage key (relative path) for a snapshot."""
    return (
        f"{snapshot.dataset}/published_date={snapshot.published_at:%Y-%m-%d}/"
        f"{snapshot.snapshot_id}.csv"
    )


class RawStore(Protocol):
    """Anything that can store raw files by key."""

    def exists(self, key: str) -> bool: ...

    def write(self, key: str, content: bytes) -> str:
        """Store the content and return where it went (path or URI)."""
        ...


class LocalRawStore:
    """Stores raw files under a local folder."""

    def __init__(self, root: Path):
        self.root = root

    def exists(self, key: str) -> bool:
        return (self.root / key).exists()

    def write(self, key: str, content: bytes) -> str:
        path = self.root / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return str(path)

    def list_keys(self, dataset: str) -> list[str]:
        """All stored keys for a dataset, oldest snapshot first."""
        files = (self.root / dataset).glob("published_date=*/*.csv")
        return sorted(str(f.relative_to(self.root)) for f in files)


class S3RawStore:
    """Stores raw files in an S3 bucket. Needs AWS credentials in the environment."""

    def __init__(self, bucket: str, prefix: str, region: str):
        import boto3  # imported here so local-only runs don't need AWS set up

        self.bucket = bucket
        self.prefix = prefix.strip("/")
        self._s3 = boto3.client("s3", region_name=region)

    def _full_key(self, key: str) -> str:
        return f"{self.prefix}/{key}"

    def exists(self, key: str) -> bool:
        from botocore.exceptions import ClientError

        try:
            self._s3.head_object(Bucket=self.bucket, Key=self._full_key(key))
            return True
        except ClientError:
            return False

    def write(self, key: str, content: bytes) -> str:
        self._s3.put_object(
            Bucket=self.bucket, Key=self._full_key(key), Body=content, ContentType="text/csv"
        )
        return f"s3://{self.bucket}/{self._full_key(key)}"
