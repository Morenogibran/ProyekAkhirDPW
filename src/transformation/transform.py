"""Cleaning dan standardisasi data tervalidasi -> data/clean.

Setiap keputusan cleaning dicatat di reports/cleaning_log.json agar dampaknya
terhadap analisis dapat dijelaskan di laporan akhir.
"""

from __future__ import annotations

import json
import logging

import numpy as np
import pandas as pd

from src.config import SOURCE_FILES, Paths, default_paths

log = logging.getLogger(__name__)

DIM_COLS = ["product_weight_g", "product_length_cm", "product_height_cm", "product_width_cm"]
NUM_COLS = [
    "product_name_lenght",
    "product_description_lenght",
    "product_photos_qty",
    *DIM_COLS,
]


def clean_customers(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["customer_city"] = out["customer_city"].str.strip().str.lower()
    out["customer_state"] = out["customer_state"].str.strip().str.upper()
    return out


def clean_sellers(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["seller_city"] = out["seller_city"].str.strip().str.lower()
    out["seller_state"] = out["seller_state"].str.strip().str.upper()
    return out


def clean_orders(orders: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Buang pesanan dengan tanggal terkirim lebih awal dari tanggal pembelian."""
    impossible = orders["order_delivered_customer_date"].notna() & (
        orders["order_delivered_customer_date"] < orders["order_purchase_timestamp"]
    )
    out = orders[~impossible].reset_index(drop=True)
    return out, {"dropped_delivered_before_purchase": int(impossible.sum())}


def clean_products(products: pd.DataFrame, translation: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Terjemahkan kategori, imputasi (median kategori -> global), cap outlier p99."""
    tr = translation[["product_category_name", "product_category_name_english"]]
    tr = tr.drop_duplicates("product_category_name")
    out = products.merge(tr, on="product_category_name", how="left")
    out["product_category_name_english"] = (
        out["product_category_name_english"].fillna(out["product_category_name"]).fillna("unknown")
    )

    out[NUM_COLS] = out[NUM_COLS].astype("float64")
    zero_weight = out["product_weight_g"] <= 0
    out.loc[zero_weight, "product_weight_g"] = np.nan  # berat 0 g tidak masuk akal

    stats: dict = {"zero_weight_set_missing": int(zero_weight.sum())}
    stats["imputed"] = {c: int(out[c].isna().sum()) for c in NUM_COLS}
    for col in NUM_COLS:
        cat_median = out.groupby("product_category_name_english")[col].transform("median")
        out[col] = out[col].fillna(cat_median).fillna(out[col].median())

    stats["capped_at_p99"] = {}
    for col in DIM_COLS:
        cap = out[col].quantile(0.99)
        stats["capped_at_p99"][col] = int((out[col] > cap).sum())
        out[col] = out[col].clip(upper=cap)
    return out, stats


def transform_all(paths: Paths | None = None) -> dict:
    paths = paths or default_paths()
    data = {t: pd.read_parquet(paths.validated / f"{t}.parquet") for t in SOURCE_FILES}
    cleaning_log: dict = {}

    customers = clean_customers(data["customers"])
    sellers = clean_sellers(data["sellers"])
    orders, orders_stats = clean_orders(data["orders"])
    products, products_stats = clean_products(data["products"], data["category_translation"])
    cleaning_log["orders"] = {
        "rows_in": len(data["orders"]),
        "rows_out": len(orders),
        **orders_stats,
    }
    cleaning_log["products"] = {"rows_in": len(data["products"]), **products_stats}

    order_ids = set(orders["order_id"])
    items = data["order_items"]
    keep = (
        items["order_id"].isin(order_ids)
        & items["product_id"].isin(set(products["product_id"]))
        & items["seller_id"].isin(set(sellers["seller_id"]))
    )
    cleaning_log["order_items"] = {
        "rows_in": len(items),
        "dropped_orphans": int((~keep).sum()),
        "rows_out": int(keep.sum()),
    }
    items = items[keep].reset_index(drop=True)

    payments = data["order_payments"]
    keep = payments["order_id"].isin(order_ids)
    cleaning_log["order_payments"] = {
        "rows_in": len(payments),
        "dropped_orphans": int((~keep).sum()),
        "rows_out": int(keep.sum()),
    }
    payments = payments[keep].reset_index(drop=True)

    reviews = data["order_reviews"]
    in_orders = reviews["order_id"].isin(order_ids)
    reviews = reviews[in_orders].sort_values("review_answer_timestamp")
    deduped = reviews.drop_duplicates("order_id", keep="last").reset_index(drop=True)
    cleaning_log["order_reviews"] = {
        "rows_in": len(data["order_reviews"]),
        "dropped_orphans": int((~in_orders).sum()),
        "dropped_multiple_reviews_per_order": int(len(reviews) - len(deduped)),
        "rows_out": len(deduped),
    }

    outputs = {
        "customers": customers,
        "sellers": sellers,
        "orders": orders,
        "products": products,
        "order_items": items,
        "order_payments": payments,
        "order_reviews": deduped,
        "category_translation": data["category_translation"],
    }
    paths.clean.mkdir(parents=True, exist_ok=True)
    for name, df in outputs.items():
        df.to_parquet(paths.clean / f"{name}.parquet", index=False)

    paths.report_dir.mkdir(parents=True, exist_ok=True)
    (paths.report_dir / "cleaning_log.json").write_text(json.dumps(cleaning_log, indent=2))
    log.info("Transformasi selesai: %s", cleaning_log)
    return cleaning_log
