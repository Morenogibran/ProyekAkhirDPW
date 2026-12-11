"""Konfigurasi terpusat: lokasi folder data dan nama file sumber.

Semua lokasi dapat diubah lewat environment variable sehingga kode yang sama
berjalan di laptop (WSL), di dalam container Airflow, dan di CI.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(os.getenv("PROJECT_DIR", Path(__file__).resolve().parents[1]))

# Nama tabel logis -> nama file CSV pada dataset Kaggle "olistbr/brazilian-ecommerce"
SOURCE_FILES: dict[str, str] = {
    "customers": "olist_customers_dataset.csv",
    "orders": "olist_orders_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "order_payments": "olist_order_payments_dataset.csv",
    "order_reviews": "olist_order_reviews_dataset.csv",
    "products": "olist_products_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
}

# Batas rasio baris ditolak per tabel sebelum pipeline dihentikan.
MAX_REJECT_RATIO = float(os.getenv("MAX_REJECT_RATIO", "0.05"))


@dataclass(frozen=True)
class Paths:
    data_dir: Path
    source_dir: Path
    sql_dir: Path
    report_dir: Path

    @property
    def raw(self) -> Path:
        return self.data_dir / "raw"

    @property
    def validated(self) -> Path:
        return self.data_dir / "validated"

    @property
    def quarantine(self) -> Path:
        return self.data_dir / "quarantine"

    @property
    def clean(self) -> Path:
        return self.data_dir / "clean"

    @property
    def state(self) -> Path:
        return self.data_dir / "state"

    @property
    def model_dir(self) -> Path:
        return self.data_dir / "models"

    @property
    def warehouse_path(self) -> Path:
        return self.data_dir / "warehouse" / "olist.duckdb"

    @property
    def figures(self) -> Path:
        return self.report_dir / "figures"

    @classmethod
    def from_env(cls) -> Paths:
        data_dir = Path(os.getenv("DATA_DIR", BASE_DIR / "data"))
        return cls(
            data_dir=data_dir,
            source_dir=Path(os.getenv("SOURCE_DIR", data_dir / "source")),
            sql_dir=BASE_DIR / "sql",
            report_dir=Path(os.getenv("REPORT_DIR", BASE_DIR / "reports")),
        )

    @classmethod
    def for_data_dir(
        cls,
        data_dir: Path,
        source_dir: Path | None = None,
        report_dir: Path | None = None,
    ) -> Paths:
        return cls(
            data_dir=data_dir,
            source_dir=source_dir or data_dir / "source",
            sql_dir=BASE_DIR / "sql",
            report_dir=report_dir or data_dir / "reports",
        )


def default_paths() -> Paths:
    return Paths.from_env()
