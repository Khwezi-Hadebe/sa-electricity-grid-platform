from datetime import datetime

import pytest

from gridplatform.ingestion.datasets import STATION_BUILD_UP, SYSTEM_DEMAND, get_dataset
from gridplatform.ingestion.eskom_client import EskomClient, Snapshot, is_snapshot_of
from gridplatform.ingestion.ingest import store_snapshots
from gridplatform.ingestion.raw_store import LocalRawStore, snapshot_key

SNAPSHOT = Snapshot(
    dataset="station_build_up",
    url="https://example.org/uploads/2022/11/Station_Build_Up-12.csv",
    published_at=datetime(2022, 11, 3, 6, 10, 49),
)


@pytest.mark.parametrize(
    ("file_name", "expected"),
    [
        ("Station_Build_Up.csv", True),
        ("Station_Build_Up-12.csv", True),
        ("Station_Build_Up_Yesterday-3.csv", False),
        ("Station_Build_Up-12.xlsx", False),
    ],
)
def test_is_snapshot_of_filters_out_similar_file_names(file_name, expected):
    assert is_snapshot_of(file_name, STATION_BUILD_UP) is expected


def test_snapshot_id_and_key_are_sortable_by_publish_time():
    assert SNAPSHOT.snapshot_id == "20221103T061049_Station_Build_Up-12"
    assert snapshot_key(SNAPSHOT) == (
        "station_build_up/published_date=2022-11-03/20221103T061049_Station_Build_Up-12.csv"
    )


def test_get_dataset_unknown_name_lists_known_names():
    assert get_dataset("system_demand") is SYSTEM_DEMAND
    with pytest.raises(KeyError, match="station_build_up"):
        get_dataset("nope")


def test_client_parses_media_api_items():
    items = [
        {"date": "2026-12-06T12:11:43", "source_url": "https://x/2026/12/Station_Build_Up.csv"},
        {"date": "2026-12-06T12:10:46", "source_url": "https://x/Station_Build_Up_Yesterday.csv"},
    ]
    snapshots = list(EskomClient._to_snapshots(items, STATION_BUILD_UP))
    assert [s.file_name for s in snapshots] == ["Station_Build_Up.csv"]
    assert snapshots[0].published_at == datetime(2026, 12, 6, 12, 11, 43)


class FakeClient:
    def __init__(self):
        self.downloads = 0

    def download(self, snapshot):
        self.downloads += 1
        return b"Date_Time_Hour_Beginning,Wind\n2022-11-01 00:00:00,1000\n"


def test_store_snapshots_skips_files_already_stored(tmp_path):
    client = FakeClient()
    stores = [LocalRawStore(tmp_path)]

    first = store_snapshots(client, stores, [SNAPSHOT], STATION_BUILD_UP)
    second = store_snapshots(client, stores, [SNAPSHOT], STATION_BUILD_UP)

    assert (first.downloaded, first.skipped) == (1, 0)
    assert (second.downloaded, second.skipped) == (0, 1)
    assert client.downloads == 1
    assert stores[0].list_keys("station_build_up") == [snapshot_key(SNAPSHOT)]
