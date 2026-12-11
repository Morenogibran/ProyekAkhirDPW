"""CLI untuk menjalankan pipeline tanpa Airflow (dipakai juga oleh test dan Makefile).

Contoh:
    python -m src.pipeline                 # semua stage berurutan
    python -m src.pipeline --stage ingest  # satu stage saja
    python -m src.pipeline --simulate-failure
"""

from __future__ import annotations

import argparse
import logging
import sys

from src.analytics.eda import run_eda
from src.config import Paths, default_paths
from src.ingestion.ingest import ingest_all
from src.modeling.train import train_model
from src.monitoring.alerts import send_alert
from src.transformation.transform import transform_all
from src.transformation.warehouse import build_warehouse
from src.validation.validator import validate_all
from src.validation.warehouse_checks import run_warehouse_checks

STAGES = ["ingest", "validate", "transform", "load", "check", "eda", "train"]


def run_stage(
    stage: str,
    paths: Paths | None = None,
    full_refresh: bool = False,
    simulate_failure: bool = False,
):
    paths = paths or default_paths()
    if stage == "ingest":
        return ingest_all(paths, full_refresh=full_refresh)
    if stage == "validate":
        return validate_all(paths, simulate_failure=simulate_failure)
    if stage == "transform":
        return transform_all(paths)
    if stage == "load":
        return build_warehouse(paths)
    if stage == "check":
        return run_warehouse_checks(paths)
    if stage == "eda":
        return run_eda(paths)
    if stage == "train":
        return train_model(paths)
    raise ValueError(f"Stage tidak dikenal: {stage}")


def run_all(paths=None, full_refresh=False, simulate_failure=False) -> dict:
    results = {}
    for stage in STAGES:
        results[stage] = run_stage(stage, paths, full_refresh, simulate_failure)
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Olist delivery pipeline")
    parser.add_argument("--stage", choices=STAGES, help="jalankan satu stage saja")
    parser.add_argument("--full-refresh", action="store_true")
    parser.add_argument("--simulate-failure", action="store_true")
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    try:
        if args.stage:
            run_stage(args.stage, None, args.full_refresh, args.simulate_failure)
        else:
            run_all(None, args.full_refresh, args.simulate_failure)
    except Exception as exc:
        send_alert(f"Pipeline CLI gagal: {exc}")
        logging.getLogger(__name__).exception("Pipeline gagal")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
