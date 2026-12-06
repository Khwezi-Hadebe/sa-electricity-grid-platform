"""The Eskom Data Portal files this project ingests.

Eskom republishes each file every few hours as a rolling window (7 or 14 days of
hourly values). Every republish is kept in the portal's WordPress media library with
a numbered suffix, e.g. ``Station_Build_Up-12.csv``. That archive is what makes a
history back to 2022 possible.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Dataset:
    """One Eskom CSV file and how to recognise it."""

    name: str  # our table-friendly name
    file_stem: str  # Eskom's file name without suffix or ".csv"
    timestamp_column: str  # column holding the hour-beginning timestamp
    description: str


STATION_BUILD_UP = Dataset(
    name="station_build_up",
    file_stem="Station_Build_Up",
    timestamp_column="Date_Time_Hour_Beginning",
    description="Hourly generation by source, plus load reduction (load-shedding) in MW.",
)

SYSTEM_DEMAND = Dataset(
    name="system_demand",
    file_stem="System_hourly_actual_and_forecasted_demand",
    timestamp_column="DateTimeKey",
    description="Hourly actual and Eskom-forecast demand (residual and RSA contracted) in MW.",
)

UNPLANNED_OUTAGES = Dataset(
    name="unplanned_outages",
    file_stem="Hourly_UCLF_and_OCLF_Trend",
    timestamp_column="DateTimeKey",
    description="Hourly unplanned (UCLF) plus other (OCLF) capability loss in MW.",
)

ALL_DATASETS: tuple[Dataset, ...] = (STATION_BUILD_UP, SYSTEM_DEMAND, UNPLANNED_OUTAGES)


def get_dataset(name: str) -> Dataset:
    """Look up a dataset by its name."""
    for dataset in ALL_DATASETS:
        if dataset.name == name:
            return dataset
    known = ", ".join(d.name for d in ALL_DATASETS)
    raise KeyError(f"Unknown dataset {name!r}. Known datasets: {known}")
