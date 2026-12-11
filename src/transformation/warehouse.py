"""Muat data bersih ke DuckDB dan bangun star schema memakai file SQL di sql/."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

import duckdb

from src.config import SOURCE_FILES, Paths, default_paths

log = logging.getLogger(__name__)

TABLES_TO_COUNT = [
    "dim_customer",
    "dim_seller",
    "dim_product",
    "dim_date",
    "fact_orders",
    "fact_order_items",
    "mart_delivery_features",
]


def split_sql(text: str) -> list[str]:
    lines = [ln for ln in text.splitlines() if not ln.strip().startswith("--")]
    return [s.strip() for s in "\n".join(lines).split(";") if s.strip()]


def build_warehouse(paths: Paths | None = None) -> dict:
    paths = paths or default_paths()
    paths.warehouse_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(paths.warehouse_path))
    try:
        for table in SOURCE_FILES:
            parquet = (paths.clean / f"{table}.parquet").as_posix()
            con.execute(
                f"CREATE OR REPLACE TABLE stg_{table} AS SELECT * FROM read_parquet('{parquet}')"
            )
        for sql_file in sorted(paths.sql_dir.glob("*.sql")):
            for stmt in split_sql(sql_file.read_text()):
                con.execute(stmt)
            log.info("Menjalankan %s", sql_file.name)

        counts = {
            t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in TABLES_TO_COUNT
        }
        con.execute(
            "CREATE TABLE IF NOT EXISTS meta_run_log "
            "(run_ts TIMESTAMP, table_name VARCHAR, row_count BIGINT)"
        )
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        con.executemany(
            "INSERT INTO meta_run_log VALUES (?, ?, ?)",
            [(now, name, int(n)) for name, n in counts.items()],
        )
    finally:
        con.close()
    log.info("Warehouse dibangun: %s", counts)
    return counts
