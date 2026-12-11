"""Buat sampel kecil (data/sample) dari dataset Olist ASLI untuk dibagikan di repository.

Contoh:
    python scripts/make_sample.py --n-orders 3000
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

SRC_DEFAULT = Path("data/source")
OUT_DEFAULT = Path("data/sample")


def read(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=SRC_DEFAULT)
    ap.add_argument("--out", type=Path, default=OUT_DEFAULT)
    ap.add_argument("--n-orders", type=int, default=3000)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    orders = read(args.source / "olist_orders_dataset.csv")
    orders = orders.sample(n=min(args.n_orders, len(orders)), random_state=args.seed)
    order_ids = set(orders["order_id"])

    items = read(args.source / "olist_order_items_dataset.csv")
    items = items[items["order_id"].isin(order_ids)]
    payments = read(args.source / "olist_order_payments_dataset.csv")
    payments = payments[payments["order_id"].isin(order_ids)]
    reviews = read(args.source / "olist_order_reviews_dataset.csv")
    reviews = reviews[reviews["order_id"].isin(order_ids)]
    customers = read(args.source / "olist_customers_dataset.csv")
    customers = customers[customers["customer_id"].isin(set(orders["customer_id"]))]
    products = read(args.source / "olist_products_dataset.csv")
    products = products[products["product_id"].isin(set(items["product_id"]))]
    sellers = read(args.source / "olist_sellers_dataset.csv")
    sellers = sellers[sellers["seller_id"].isin(set(items["seller_id"]))]
    translation = read(args.source / "product_category_name_translation.csv")

    outputs = {
        "olist_orders_dataset.csv": orders,
        "olist_order_items_dataset.csv": items,
        "olist_order_payments_dataset.csv": payments,
        "olist_order_reviews_dataset.csv": reviews,
        "olist_customers_dataset.csv": customers,
        "olist_products_dataset.csv": products,
        "olist_sellers_dataset.csv": sellers,
        "product_category_name_translation.csv": translation,
    }
    for name, df in outputs.items():
        df.to_csv(args.out / name, index=False)
        print(f"{name}: {len(df)} baris")


if __name__ == "__main__":
    main()
