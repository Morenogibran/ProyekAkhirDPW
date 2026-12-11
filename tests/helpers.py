"""Generator CSV sintetis berskema Olist - HANYA untuk fixture test.

Dataset utama proyek tetap data asli dari Kaggle; data ini tidak dipakai untuk analisis.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

FMT = "%Y-%m-%d %H:%M:%S"
STATES = ["SP", "RJ", "MG", "RS", "PR"]


def _fmt(series: pd.Series) -> pd.Series:
    return series.dt.strftime(FMT).fillna("")


def make_source_csvs(out_dir: Path, n_orders: int = 400, seed: int = 7, start="2017-01-01") -> None:
    rng = np.random.default_rng(seed)
    out_dir.mkdir(parents=True, exist_ok=True)
    ids = np.arange(n_orders)

    state = rng.choice(STATES, n_orders)
    purchase = pd.Series(
        pd.Timestamp(start) + pd.to_timedelta(rng.integers(0, 300 * 86400, n_orders), unit="s")
    )
    est_days = rng.integers(10, 30, n_orders)
    actual_days = np.clip(est_days + rng.normal(-3 + (state == "RJ") * 7, 4, n_orders), 2, None)
    status = rng.choice(["delivered", "shipped", "canceled"], n_orders, p=[0.9, 0.05, 0.05])

    delivered = (purchase + pd.to_timedelta(actual_days, unit="D")).where(status == "delivered")
    delivered.iloc[0] = purchase.iloc[0] - pd.Timedelta(days=1)  # anomali: terkirim sebelum beli
    status[0] = "delivered"
    carrier = (purchase + pd.to_timedelta(rng.integers(1, 4, n_orders), unit="D")).where(
        status != "canceled"
    )
    approved = purchase + pd.to_timedelta(rng.integers(1, 12, n_orders), unit="h")
    estimated = purchase + pd.to_timedelta(est_days, unit="D")

    orders = pd.DataFrame(
        {
            "order_id": [f"o{i}" for i in ids],
            "customer_id": [f"c{i}" for i in ids],
            "order_status": status,
            "order_purchase_timestamp": _fmt(purchase),
            "order_approved_at": _fmt(approved),
            "order_delivered_carrier_date": _fmt(carrier),
            "order_delivered_customer_date": _fmt(delivered),
            "order_estimated_delivery_date": _fmt(estimated),
        }
    )
    customers = pd.DataFrame(
        {
            "customer_id": [f"c{i}" for i in ids],
            "customer_unique_id": [f"u{i}" for i in ids],
            "customer_zip_code_prefix": rng.integers(10000, 99999, n_orders).astype(str),
            "customer_city": [" Sao Paulo " if s == "SP" else "Rio" for s in state],
            "customer_state": [s.lower() if i % 50 == 0 else s for i, s in enumerate(state)],
        }
    )
    n_sellers, n_products = 30, 60
    sellers = pd.DataFrame(
        {
            "seller_id": [f"s{i}" for i in range(n_sellers)],
            "seller_zip_code_prefix": rng.integers(10000, 99999, n_sellers).astype(str),
            "seller_city": "campinas",
            "seller_state": rng.choice(STATES, n_sellers),
        }
    )
    categories = np.array(["cat_a", "cat_b", "cat_c", "cat_x"], dtype=object)
    weight = rng.integers(100, 5000, n_products).astype(float)
    weight[0], weight[1], weight[2] = np.nan, 0, 500000  # missing, nol, outlier
    products = pd.DataFrame(
        {
            "product_id": [f"p{i}" for i in range(n_products)],
            "product_category_name": rng.choice(categories, n_products),
            "product_name_lenght": rng.integers(20, 60, n_products),
            "product_description_lenght": rng.integers(100, 900, n_products),
            "product_photos_qty": rng.integers(1, 6, n_products),
            "product_weight_g": weight,
            "product_length_cm": rng.integers(10, 60, n_products).astype(float),
            "product_height_cm": rng.integers(5, 40, n_products).astype(float),
            "product_width_cm": rng.integers(10, 50, n_products).astype(float),
        }
    )
    products.loc[3, "product_category_name"] = None
    translation = pd.DataFrame(
        {
            "product_category_name": ["cat_a", "cat_b", "cat_c"],
            "product_category_name_english": ["category a", "category b", "category c"],
        }
    )

    item_rows = []
    for i in ids:
        for k in range(1, int(rng.integers(1, 4)) + 1):
            item_rows.append(
                {
                    "order_id": f"o{i}",
                    "order_item_id": str(k),
                    "product_id": f"p{rng.integers(0, n_products)}",
                    "seller_id": f"s{rng.integers(0, n_sellers)}",
                    "shipping_limit_date": purchase.iloc[i].strftime(FMT),
                    "price": round(float(rng.lognormal(4, 0.6)), 2),
                    "freight_value": round(float(rng.uniform(5, 40)), 2),
                }
            )
    items = pd.DataFrame(item_rows)
    items.loc[len(items)] = ["ghost", "1", "p1", "s1", "2017-02-01 10:00:00", 10.0, 5.0]  # yatim
    items.loc[len(items)] = ["o5", "9", "p1", "s1", "2017-02-01 10:00:00", -5.0, 5.0]  # harga < 0

    payments = pd.DataFrame(
        {
            "order_id": [f"o{i}" for i in ids],
            "payment_sequential": "1",
            "payment_type": rng.choice(["credit_card", "boleto", "voucher"], n_orders),
            "payment_installments": rng.integers(1, 7, n_orders).astype(str),
            "payment_value": np.round(rng.uniform(30, 400, n_orders), 2),
        }
    )
    payments.loc[len(payments)] = ["ghost", "1", "boleto", "1", 20.0]

    delivered_ids = [i for i in ids if status[i] == "delivered"]
    reviews = pd.DataFrame(
        {
            "review_id": [f"r{i}" for i in delivered_ids],
            "order_id": [f"o{i}" for i in delivered_ids],
            "review_score": rng.integers(1, 6, len(delivered_ids)).astype(str),
            "review_comment_title": "",
            "review_comment_message": "",
            "review_creation_date": "2017-06-01 00:00:00",
            "review_answer_timestamp": "2017-06-02 10:00:00",
        }
    )
    reviews.loc[len(reviews)] = [
        "r_dup",
        "o0",
        "1",
        "",
        "",
        "2017-06-01 00:00:00",
        "2017-07-01 10:00:00",
    ]

    files = {
        "olist_orders_dataset.csv": orders,
        "olist_customers_dataset.csv": customers,
        "olist_sellers_dataset.csv": sellers,
        "olist_products_dataset.csv": products,
        "olist_order_items_dataset.csv": items,
        "olist_order_payments_dataset.csv": payments,
        "olist_order_reviews_dataset.csv": reviews,
        "product_category_name_translation.csv": translation,
    }
    for name, df in files.items():
        df.to_csv(out_dir / name, index=False)
