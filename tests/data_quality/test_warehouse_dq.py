import shutil

import duckdb
import pytest

from src.validation.validator import DataQualityError
from src.validation.warehouse_checks import CHECKS, run_warehouse_checks


def test_all_warehouse_checks_pass(built_env):
    results = run_warehouse_checks(built_env)
    assert len(results) == len(CHECKS)
    assert all(r["passed"] for r in results), [r for r in results if not r["passed"]]


def test_late_flag_matches_dates(built_env):
    con = duckdb.connect(str(built_env.warehouse_path), read_only=True)
    try:
        wrong = con.execute(
            "SELECT COUNT(*) FROM fact_orders WHERE order_delivered_customer_date IS NOT NULL "
            "AND is_late <> CAST(order_delivered_customer_date > order_estimated_delivery_date "
            "AS INTEGER)"
        ).fetchone()[0]
        leak_cols = {r[0] for r in con.execute("DESCRIBE mart_delivery_features").fetchall()} & {
            "review_score",
            "order_delivered_customer_date",
            "delivery_days",
        }
    finally:
        con.close()
    assert wrong == 0
    assert not leak_cols  # tidak ada kolom yang bocor dari masa depan


def test_fact_row_counts_follow_cleaned_staging(built_env):
    con = duckdb.connect(str(built_env.warehouse_path), read_only=True)
    try:
        stg = con.execute("SELECT COUNT(*) FROM stg_order_items").fetchone()[0]
        fact = con.execute("SELECT COUNT(*) FROM fact_order_items").fetchone()[0]
    finally:
        con.close()
    assert stg == fact


def test_checks_detect_corruption(built_env, tmp_path):
    copy = tmp_path / "broken.duckdb"
    shutil.copy(built_env.warehouse_path, copy)
    con = duckdb.connect(str(copy))
    con.execute("UPDATE fact_order_items SET customer_key = -1 WHERE rowid = 0")
    con.close()
    with pytest.raises(DataQualityError):
        run_warehouse_checks(built_env, db_path=str(copy))
