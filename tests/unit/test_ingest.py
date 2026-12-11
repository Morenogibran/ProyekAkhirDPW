import pandas as pd

from src.ingestion.ingest import ingest_all, load_watermark, read_raw


def test_ingest_is_idempotent(fresh_env):
    ingest_all(fresh_env)
    first = read_raw("orders", fresh_env)
    again = ingest_all(fresh_env)
    second = read_raw("orders", fresh_env)
    assert len(first) == len(second) == 400
    assert second["order_id"].is_unique
    assert again["orders"]["new_rows"] == 0


def test_incremental_loads_only_new_orders(fresh_env):
    ingest_all(fresh_env)
    watermark = load_watermark(fresh_env)
    assert watermark is not None

    src = fresh_env.source_dir / "olist_orders_dataset.csv"
    df = pd.read_csv(src, dtype=str)
    extra = df.iloc[[5]].copy()
    extra["order_id"] = "o_new"
    extra["order_purchase_timestamp"] = (watermark + pd.Timedelta(days=3)).strftime(
        "%Y-%m-%d %H:%M:%S"
    )
    pd.concat([df, extra]).to_csv(src, index=False)

    summary = ingest_all(fresh_env)
    assert summary["orders"]["new_rows"] == 1
    raw = read_raw("orders", fresh_env)
    assert len(raw) == 401
    assert load_watermark(fresh_env) > watermark


def test_full_refresh_rebuilds_without_duplicates(fresh_env):
    ingest_all(fresh_env)
    ingest_all(fresh_env, full_refresh=True)
    raw = read_raw("orders", fresh_env)
    assert len(raw) == 400 and raw["order_id"].is_unique


def test_lineage_columns_present(fresh_env):
    ingest_all(fresh_env)
    raw = read_raw("customers", fresh_env)
    assert {"_source_file", "_ingested_at"} <= set(raw.columns)
    assert raw["_source_file"].iloc[0] == "olist_customers_dataset.csv"
