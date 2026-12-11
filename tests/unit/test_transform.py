import json

import numpy as np
import pandas as pd

from src.transformation.transform import DIM_COLS, NUM_COLS, clean_orders, clean_products


def _products():
    return pd.DataFrame(
        {
            "product_id": ["p1", "p2", "p3", "p4", "p5"],
            "product_category_name": ["a", "a", "a", "b", None],
            "product_name_lenght": [10.0, 20.0, np.nan, 30.0, 40.0],
            "product_description_lenght": [100.0] * 5,
            "product_photos_qty": [1.0, 2.0, 3.0, 4.0, 5.0],
            "product_weight_g": [100.0, 300.0, np.nan, 0.0, 1_000_000.0],
            "product_length_cm": [10.0] * 5,
            "product_height_cm": [10.0] * 5,
            "product_width_cm": [10.0] * 5,
        }
    )


def test_clean_products_imputes_translates_and_caps():
    translation = pd.DataFrame(
        {"product_category_name": ["a"], "product_category_name_english": ["alpha"]}
    )
    out, stats = clean_products(_products(), translation)
    assert not out[NUM_COLS].isna().any().any()
    assert out.loc[2, "product_weight_g"] == 200.0  # median kategori a (100, 300)
    assert out.loc[3, "product_weight_g"] > 0  # berat 0 dianggap missing lalu diimputasi
    assert out["product_weight_g"].max() < 1_000_000
    assert list(out["product_category_name_english"]) == ["alpha", "alpha", "alpha", "b", "unknown"]
    assert stats["zero_weight_set_missing"] == 1
    assert all(c in stats["capped_at_p99"] for c in DIM_COLS)


def test_clean_orders_drops_impossible_delivery_dates():
    orders = pd.DataFrame(
        {
            "order_id": ["a", "b"],
            "order_purchase_timestamp": pd.to_datetime(["2017-01-10", "2017-01-10"]),
            "order_delivered_customer_date": pd.to_datetime(["2017-01-05", "2017-01-20"]),
        }
    )
    out, stats = clean_orders(orders)
    assert list(out["order_id"]) == ["b"]
    assert stats["dropped_delivered_before_purchase"] == 1


def test_transform_all_logs_cleaning_impact(built_env):
    log = json.loads((built_env.report_dir / "cleaning_log.json").read_text())
    assert log["orders"]["dropped_delivered_before_purchase"] == 1
    # Item/payment yatim ("ghost") plus anak dari pesanan yang dibuang (o0) ikut dibuang.
    assert log["order_items"]["dropped_orphans"] >= 2
    assert log["order_payments"]["dropped_orphans"] == 2
    items = pd.read_parquet(built_env.clean / "order_items.parquet")
    assert not items["order_id"].isin(["ghost", "o0"]).any()
    reviews = pd.read_parquet(built_env.clean / "order_reviews.parquet")
    assert reviews["order_id"].is_unique


def test_multiple_reviews_per_order_exist_before_cleaning(built_env):
    reviews = pd.read_parquet(built_env.validated / "order_reviews.parquet")
    assert reviews["order_id"].duplicated().sum() == 1  # o0 punya 2 review sebelum cleaning


def test_clean_customers_standardised(built_env):
    clean = pd.read_parquet(built_env.clean / "customers.parquet")
    assert clean["customer_state"].str.isupper().all()
    assert (clean["customer_city"] == clean["customer_city"].str.strip().str.lower()).all()
