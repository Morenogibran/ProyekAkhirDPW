"""Ingestion: CSV sumber -> Parquet raw.

- Semua kolom dibaca sebagai string agar tidak ada koersi tipe diam-diam;
  pengecekan tipe dilakukan eksplisit oleh modul validasi (kontrak data).
- Tabel `orders` dimuat secara incremental memakai watermark
  `order_purchase_timestamp`, disimpan per partisi bulan.
- Tabel lain dimuat sebagai snapshot (ditimpa), sehingga aman dijalankan ulang.
- Setiap baris diberi `_source_file` dan `_ingested_at` untuk lineage.
"""

from __future__ import annotations

import json
import logging
import shutil
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from src.config import SOURCE_FILES, Paths, default_paths

log = logging.getLogger(__name__)

WATERMARK_COLUMN = "order_purchase_timestamp"
TS_FORMAT = "%Y-%m-%d %H:%M:%S"
WATERMARK_FILE = "orders_watermark.json"
META_COLUMNS = ["_source_file", "_ingested_at"]


def _write_parquet(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)


def read_source(table: str, paths: Paths) -> pd.DataFrame:
    file = paths.source_dir / SOURCE_FILES[table]
    if not file.exists():
        raise FileNotFoundError(
            f"File sumber tidak ditemukan: {file}. Unduh dataset Kaggle terlebih dahulu."
        )
    df = pd.read_csv(file, dtype=str)
    df["_source_file"] = file.name
    df["_ingested_at"] = datetime.now(timezone.utc).isoformat()
    return df


def load_watermark(paths: Paths) -> pd.Timestamp | None:
    file = paths.state / WATERMARK_FILE
    if not file.exists():
        return None
    return pd.Timestamp(json.loads(file.read_text())["watermark"])


def save_watermark(paths: Paths, value: pd.Timestamp) -> None:
    paths.state.mkdir(parents=True, exist_ok=True)
    (paths.state / WATERMARK_FILE).write_text(json.dumps({"watermark": str(value)}))


def ingest_snapshot(table: str, paths: Paths) -> int:
    df = read_source(table, paths)
    _write_parquet(df, paths.raw / f"{table}.parquet")
    log.info("Ingest snapshot %s: %d baris", table, len(df))
    return len(df)


def ingest_orders(paths: Paths, full_refresh: bool = False) -> dict:
    df = read_source("orders", paths)
    ts = pd.to_datetime(df[WATERMARK_COLUMN], format=TS_FORMAT, errors="coerce")
    orders_dir = paths.raw / "orders"

    if full_refresh:
        shutil.rmtree(orders_dir, ignore_errors=True)
        watermark = None
    else:
        watermark = load_watermark(paths)

    if watermark is None:
        mask = pd.Series(True, index=df.index)
    else:
        # Baris dengan timestamp tidak valid selalu ikut agar validasi dapat menolaknya.
        mask = ts.isna() | (ts > watermark)

    new = df[mask].copy()
    new["_month"] = ts[mask].dt.strftime("%Y-%m").fillna("unknown")
    data_cols = [c for c in df.columns if c != "_ingested_at"]

    for month, part in new.groupby("_month"):
        part = part.drop(columns="_month")
        path = orders_dir / f"month={month}.parquet"
        if path.exists() and not full_refresh:
            part = pd.concat([pd.read_parquet(path), part], ignore_index=True)
        part = part.drop_duplicates(subset=data_cols, keep="last")
        dup_id = part.duplicated(subset="order_id", keep="last") & part["order_id"].notna()
        _write_parquet(part[~dup_id], path)

    max_ts = ts.max()
    if pd.notna(max_ts):
        save_watermark(paths, max_ts if watermark is None else max(watermark, max_ts))

    log.info("Ingest orders: %d baris baru (watermark sebelumnya: %s)", len(new), watermark)
    return {"new_rows": int(len(new)), "previous_watermark": str(watermark)}


def read_raw(table: str, paths: Paths | None = None) -> pd.DataFrame:
    paths = paths or default_paths()
    if table == "orders":
        files = sorted((paths.raw / "orders").glob("month=*.parquet"))
        if not files:
            raise FileNotFoundError("Raw orders belum ada. Jalankan stage ingest.")
        return pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    return pd.read_parquet(paths.raw / f"{table}.parquet")


def ingest_all(paths: Paths | None = None, full_refresh: bool = False) -> dict:
    paths = paths or default_paths()
    summary: dict = {}
    summary["orders"] = ingest_orders(paths, full_refresh=full_refresh)
    for table in SOURCE_FILES:
        if table != "orders":
            summary[table] = {"rows": ingest_snapshot(table, paths)}
    paths.state.mkdir(parents=True, exist_ok=True)
    (paths.state / "ingestion_summary.json").write_text(json.dumps(summary, indent=2))
    return summary
