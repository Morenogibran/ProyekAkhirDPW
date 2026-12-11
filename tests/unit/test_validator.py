import pandas as pd
import pytest

from src.ingestion.ingest import ingest_all
from src.validation.validator import (
    DataQualityError,
    SchemaError,
    validate_all,
    validate_table,
)


def _items(**overrides):
    base = {
        "order_id": ["o1", "o2", "o3", "o4", "o5", "o5"],
        "order_item_id": ["1", "1", "1", "1", "1", "1"],
        "product_id": ["p1"] * 6,
        "seller_id": ["s1"] * 6,
        "shipping_limit_date": ["2017-01-01 10:00:00"] * 6,
        "price": ["10", "-1", "abc", "5", "7", "7"],
        "freight_value": ["1"] * 6,
    }
    base.update(overrides)
    return pd.DataFrame(base)


def test_rejects_range_type_and_duplicates_with_reasons():
    valid, rejected = validate_table(_items(), "order_items")
    reasons = dict(zip(rejected["order_id"], rejected["reject_reason"], strict=True))
    assert "out_of_range:price" in reasons["o2"]
    assert "invalid_float:price" in reasons["o3"]
    assert list(valid["order_id"]) == ["o1", "o4", "o5"]
    assert rejected["reject_reason"].str.contains("duplicate_key").sum() == 1


def test_valid_rows_are_cast_to_contract_types():
    valid, _ = validate_table(_items(), "order_items")
    assert str(valid["price"].dtype) == "float64"
    assert str(valid["order_item_id"].dtype) == "Int64"
    assert str(valid["shipping_limit_date"].dtype).startswith("datetime64")


def test_required_null_and_invalid_datetime_and_allowed_values():
    orders = pd.DataFrame(
        {
            "order_id": ["a", None, "c", "d"],
            "customer_id": ["x"] * 4,
            "order_status": ["delivered", "delivered", "weird", "delivered"],
            "order_purchase_timestamp": ["2017-01-01 10:00:00"] * 3 + ["01/02/2017"],
            "order_approved_at": [None] * 4,
            "order_delivered_carrier_date": [None] * 4,
            "order_delivered_customer_date": [None] * 4,
            "order_estimated_delivery_date": [None] * 4,
        }
    )
    valid, rejected = validate_table(orders, "orders")
    assert list(valid["order_id"]) == ["a"]
    joined = " ".join(rejected["reject_reason"])
    assert "null_order_id" in joined
    assert "not_allowed:order_status" in joined
    assert "invalid_datetime:order_purchase_timestamp" in joined


def test_missing_contract_column_raises_schema_error():
    with pytest.raises(SchemaError):
        validate_table(_items().drop(columns=["price"]), "order_items")


def test_validate_all_writes_quarantine_and_summary(fresh_env):
    ingest_all(fresh_env)
    summary = validate_all(fresh_env)
    assert summary["order_items"]["rows_rejected"] == 1
    assert (fresh_env.quarantine / "order_items.parquet").exists()
    quarantined = pd.read_parquet(fresh_env.quarantine / "order_items.parquet")
    assert "out_of_range:price" in quarantined["reject_reason"].iloc[0]
    assert (fresh_env.report_dir / "validation_summary.json").exists()


def test_simulated_failure_exceeds_threshold(fresh_env):
    ingest_all(fresh_env)
    with pytest.raises(DataQualityError):
        validate_all(fresh_env, simulate_failure=True)
    # Pemulihan: jalankan lagi tanpa simulasi pada data yang sama -> sukses
    assert validate_all(fresh_env)["orders"]["rows_rejected"] == 0
