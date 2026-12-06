from datetime import datetime

import pytest

from gridplatform.ingestion.datasets import STATION_BUILD_UP, SYSTEM_DEMAND, UNPLANNED_OUTAGES
from gridplatform.ingestion.parse import (
    LONG_COLUMNS,
    MalformedSnapshotError,
    parse_snapshot,
    published_at_from_snapshot_id,
    to_snake_case,
)

DEMAND_CSV = b"""\
DateTimeKey,Residual Forecast,RSA Contracted Forecast,Residual Demand,RSA Contracted Demand
2026-11-29 00:00:00,,,17661.560000000001,19417.892
2026-11-29 01:00:00,,,17403.923999999999,18925.505000000001
2026-12-07 19:00:00,24277.040000000001,26711.328000000001,,
"""


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Residual Forecast", "residual_forecast"),
        ("Manual Load Reduction(MLR)", "manual_load_reduction_mlr"),
        ("Hourly UCLF+OCLF", "hourly_uclf_oclf"),
        ("Thermal_Gen_Excl_Pumping_and_SCO", "thermal_gen_excl_pumping_and_sco"),
        ("DateTimeKey", "date_time_key"),
    ],
)
def test_to_snake_case(raw, expected):
    assert to_snake_case(raw) == expected


def test_published_at_is_read_from_snapshot_id():
    assert published_at_from_snapshot_id("20221103T061049_Station_Build_Up-12") == datetime(
        2022, 11, 3, 6, 10, 49
    )


def test_parse_snapshot_returns_long_format_without_empty_cells():
    frame = parse_snapshot(DEMAND_CSV, SYSTEM_DEMAND, "20261206T121143_System_demand")

    assert list(frame.columns) == LONG_COLUMNS
    # 2 actual hours x 2 actual metrics + 1 forecast hour x 2 forecast metrics
    assert len(frame) == 6
    assert set(frame["metric"]) == {
        "residual_demand",
        "rsa_contracted_demand",
        "residual_forecast",
        "rsa_contracted_forecast",
    }
    first = frame[(frame["metric"] == "residual_demand")].iloc[0]
    assert first["value"] == 17661.56
    assert first["hour_start"] == datetime(2026, 11, 29, 0)
    assert (frame["dataset"] == "system_demand").all()


def test_parse_snapshot_reads_semicolon_files_with_comma_decimals():
    content = (
        b"DateTimeKey;Date Time Hour Beginning;Hourly UCLF+OCLF\r\n"
        b"2022-10-01 00:00:00;2022-10-01 00:00:00;15234,5\r\n"
    )
    frame = parse_snapshot(content, UNPLANNED_OUTAGES, "20221007T225106_Hourly_UCLF")

    assert frame["metric"].tolist() == ["hourly_uclf_oclf"]  # duplicate timestamp ignored
    assert frame["value"].tolist() == [15234.5]


def test_parse_snapshot_rejects_ambiguous_comma_decimal_files():
    content = (
        b"Date_Time_Hour_Beginning,Wind,PV\n"
        b"2022-09-02 10:00:00,1714,405,1327,5\n"  # 1714.405 and 1327.5, or four numbers?
    )
    with pytest.raises(MalformedSnapshotError):
        parse_snapshot(content, STATION_BUILD_UP, "20220902T100000_Station_Build_Up-1")


def test_parse_snapshot_rejects_unexpected_layout():
    with pytest.raises(MalformedSnapshotError):
        parse_snapshot(b"Something,Else\n1,2\n", STATION_BUILD_UP, "20220902T100000_x")
