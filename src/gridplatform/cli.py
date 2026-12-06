"""Command line entry point: ``python -m gridplatform.cli <command>``.

Each command is a thin wrapper around a function that Airflow calls too.
"""

import argparse
import logging

from gridplatform.config import PROJECT_ROOT, get_settings
from gridplatform.ingestion.datasets import ALL_DATASETS, get_dataset
from gridplatform.ingestion.ingest import backfill, ingest_latest

REPORT_FILE = PROJECT_ROOT / "reports" / "model_evaluation.md"


def _selected_datasets(name: str | None):
    return [get_dataset(name)] if name else list(ALL_DATASETS)


def cmd_ingest(args: argparse.Namespace) -> None:
    settings = get_settings()
    for dataset in _selected_datasets(args.dataset):
        if args.backfill:
            result = backfill(dataset, settings, limit=args.limit)
        else:
            result = ingest_latest(dataset, settings)
        print(f"{result.dataset}: downloaded={result.downloaded} skipped={result.skipped}")


def cmd_load(args: argparse.Namespace) -> None:
    from gridplatform.warehouse.loader import load_raw_files

    settings = get_settings()
    for dataset in _selected_datasets(args.dataset):
        loaded = load_raw_files(dataset, settings)
        print(f"{dataset.name}: loaded {loaded} new snapshot files")


def cmd_train(_: argparse.Namespace) -> None:
    from gridplatform.forecasting.pipeline import train_and_evaluate

    report = train_and_evaluate(get_settings()).to_markdown()
    REPORT_FILE.parent.mkdir(exist_ok=True)
    REPORT_FILE.write_text(f"# Model evaluation\n\n{report}\n")
    print(report)
    print(f"\nSaved to {REPORT_FILE.relative_to(PROJECT_ROOT)}")


def cmd_predict(_: argparse.Namespace) -> None:
    from gridplatform.forecasting.pipeline import predict_tomorrow

    forecast = predict_tomorrow(get_settings())
    print(
        f"{forecast.forecast_date}: P(load-shedding)={forecast.load_shedding_probability:.2f}, "
        f"peak demand {forecast.peak_demand_mw:,.0f} MW"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="gridplatform")
    sub = parser.add_subparsers(dest="command", required=True)

    ingest = sub.add_parser("ingest", help="Download Eskom snapshots to the raw store")
    ingest.add_argument("--dataset", help="Only this dataset (default: all)")
    ingest.add_argument("--backfill", action="store_true", help="Fetch the whole archive")
    ingest.add_argument("--limit", type=int, help="With --backfill: only the newest N snapshots")
    ingest.set_defaults(func=cmd_ingest)

    load = sub.add_parser("load", help="Load new raw files into the local warehouse")
    load.add_argument("--dataset", help="Only this dataset (default: all)")
    load.set_defaults(func=cmd_load)

    sub.add_parser("train", help="Train and evaluate the forecasting models").set_defaults(
        func=cmd_train
    )
    sub.add_parser("predict", help="Forecast tomorrow and save it to the warehouse").set_defaults(
        func=cmd_predict
    )
    return parser


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    args = build_parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
