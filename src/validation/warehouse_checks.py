"""Data quality test pada warehouse. Setiap query mengembalikan jumlah pelanggaran (harus 0)."""

from __future__ import annotations

import json
import logging

import duckdb

from src.config import Paths, default_paths
from src.validation.validator import DataQualityError

log = logging.getLogger(__name__)

CHECKS: list[tuple[str, str]] = [
    (
        "dim_customer.customer_key unik",
        "SELECT COUNT(*) - COUNT(DISTINCT customer_key) FROM dim_customer",
    ),
    (
        "dim_seller.seller_key unik",
        "SELECT COUNT(*) - COUNT(DISTINCT seller_key) FROM dim_seller",
    ),
    (
        "dim_product.product_key unik",
        "SELECT COUNT(*) - COUNT(DISTINCT product_key) FROM dim_product",
    ),
    (
        "dim_date.date_key unik",
        "SELECT COUNT(*) - COUNT(DISTINCT date_key) FROM dim_date",
    ),
    (
        "fact_orders.order_id unik (grain: 1 baris per pesanan)",
        "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM fact_orders",
    ),
    (
        "fact_order_items (order_id, order_item_id) unik",
        "SELECT COUNT(*) - COUNT(DISTINCT (order_id, order_item_id)) FROM fact_order_items",
    ),
    (
        "FK fact_order_items -> dim_customer",
        "SELECT COUNT(*) FROM fact_order_items f "
        "LEFT JOIN dim_customer d ON d.customer_key = f.customer_key WHERE d.customer_key IS NULL",
    ),
    (
        "FK fact_order_items -> dim_seller",
        "SELECT COUNT(*) FROM fact_order_items f "
        "LEFT JOIN dim_seller d ON d.seller_key = f.seller_key WHERE d.seller_key IS NULL",
    ),
    (
        "FK fact_order_items -> dim_product",
        "SELECT COUNT(*) FROM fact_order_items f "
        "LEFT JOIN dim_product d ON d.product_key = f.product_key WHERE d.product_key IS NULL",
    ),
    (
        "FK fact_order_items -> dim_date",
        "SELECT COUNT(*) FROM fact_order_items f "
        "LEFT JOIN dim_date d ON d.date_key = f.purchase_date_key WHERE d.date_key IS NULL",
    ),
    (
        "FK fact_orders -> dim_customer",
        "SELECT COUNT(*) FROM fact_orders f "
        "LEFT JOIN dim_customer d ON d.customer_key = f.customer_key WHERE d.customer_key IS NULL",
    ),
    (
        "harga dan ongkir tidak negatif",
        "SELECT COUNT(*) FROM fact_order_items WHERE price < 0 OR freight_value < 0",
    ),
    (
        "review_score dalam rentang 1-5",
        "SELECT COUNT(*) FROM fact_orders "
        "WHERE review_score IS NOT NULL AND review_score NOT BETWEEN 1 AND 5",
    ),
    (
        "mart_delivery_features tidak kosong",
        "SELECT CASE WHEN COUNT(*) > 0 THEN 0 ELSE 1 END FROM mart_delivery_features",
    ),
    (
        "target_is_late biner dan tidak null",
        "SELECT COUNT(*) FROM mart_delivery_features "
        "WHERE target_is_late IS NULL OR target_is_late NOT IN (0, 1)",
    ),
    (
        "mart: estimated_days positif",
        "SELECT COUNT(*) FROM mart_delivery_features WHERE estimated_days <= 0",
    ),
]


def run_warehouse_checks(
    paths: Paths | None = None,
    db_path: str | None = None,
    raise_on_fail: bool = True,
) -> list[dict]:
    paths = paths or default_paths()
    con = duckdb.connect(db_path or str(paths.warehouse_path), read_only=True)
    results = []
    try:
        for name, query in CHECKS:
            violations = int(con.execute(query).fetchone()[0])
            results.append({"check": name, "violations": violations, "passed": violations == 0})
    finally:
        con.close()

    paths.report_dir.mkdir(parents=True, exist_ok=True)
    (paths.report_dir / "dq_checks_result.json").write_text(json.dumps(results, indent=2))
    failed = [r for r in results if not r["passed"]]
    for r in results:
        log.info(
            "[%s] %s (pelanggaran=%d)",
            "OK" if r["passed"] else "GAGAL",
            r["check"],
            r["violations"],
        )
    if failed and raise_on_fail:
        raise DataQualityError(
            f"{len(failed)} data quality check gagal: {[r['check'] for r in failed]}"
        )
    return results
