import json

import duckdb
import pandas as pd

from src.modeling.train import temporal_split, train_model


def test_temporal_split_keeps_order():
    df = pd.DataFrame(
        {
            "order_id": list("abcdefghij"),
            "order_purchase_timestamp": pd.date_range("2017-01-01", periods=10)[::-1],
        }
    )
    train, test = temporal_split(df, 0.2)
    assert len(train) == 8 and len(test) == 2
    assert train["order_purchase_timestamp"].max() < test["order_purchase_timestamp"].min()


def test_train_model_outputs_metrics_and_predictions(built_env):
    results = train_model(built_env)
    assert 0 <= results["random_forest"]["roc_auc"] <= 1
    assert (built_env.report_dir / "model_metrics.json").exists()
    assert json.loads((built_env.report_dir / "model_metrics.json").read_text())["train_rows"] > 0
    assert (built_env.model_dir / "delivery_late_rf.joblib").exists()

    con = duckdb.connect(str(built_env.warehouse_path), read_only=True)
    try:
        n_pred = con.execute("SELECT COUNT(*) FROM analytics_delivery_predictions").fetchone()[0]
        n_mart = con.execute("SELECT COUNT(*) FROM mart_delivery_features").fetchone()[0]
        orphan = con.execute(
            "SELECT COUNT(*) FROM analytics_delivery_predictions p "
            "LEFT JOIN mart_delivery_features m USING (order_id) WHERE m.order_id IS NULL"
        ).fetchone()[0]
    finally:
        con.close()
    assert n_pred == n_mart  # hasil analitik dapat ditelusuri ke tabel pipeline
    assert orphan == 0
