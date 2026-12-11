"""Model prediksi keterlambatan pengiriman (klasifikasi biner).

- Sumber data: tabel `mart_delivery_features` di warehouse (traceable ke pipeline).
- Split temporal: 80% pesanan paling awal untuk latih, 20% terbaru untuk uji.
- Baseline: Logistic Regression. Model utama: Random Forest.
- Prediksi disimpan ke tabel `analytics_delivery_predictions` untuk keterlacakan.
"""

from __future__ import annotations

import json
import logging

import duckdb
import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.config import Paths, default_paths

log = logging.getLogger(__name__)

NUM_FEATURES = [
    "purchase_month",
    "purchase_dow",
    "purchase_hour",
    "estimated_days",
    "approval_hours",
    "n_items",
    "n_sellers",
    "total_price",
    "total_freight",
    "freight_ratio",
    "total_weight_g",
    "avg_volume_cm3",
    "avg_photos",
    "max_installments",
    "same_state",
]
CAT_FEATURES = ["main_payment_type", "customer_state", "seller_state"]
TARGET = "target_is_late"
TEST_FRACTION = 0.2
RANDOM_STATE = 42


def _preprocessor(scale: bool) -> ColumnTransformer:
    steps = [("imp", SimpleImputer(strategy="median"))]
    if scale:
        steps.append(("scale", StandardScaler()))
    return ColumnTransformer(
        [
            ("num", Pipeline(steps), NUM_FEATURES),
            ("cat", OneHotEncoder(handle_unknown="ignore"), CAT_FEATURES),
        ]
    )


def temporal_split(df: pd.DataFrame, test_fraction: float = TEST_FRACTION):
    ordered = df.sort_values("order_purchase_timestamp").reset_index(drop=True)
    cut = int(len(ordered) * (1 - test_fraction))
    return ordered.iloc[:cut].copy(), ordered.iloc[cut:].copy()


def _metrics(y_true: np.ndarray, proba: np.ndarray, threshold: float = 0.5) -> dict:
    pred = (proba >= threshold).astype(int)
    out = {
        "n": int(len(y_true)),
        "prevalence": float(np.mean(y_true)),
        "threshold": threshold,
        "precision": float(precision_score(y_true, pred, zero_division=0)),
        "recall": float(recall_score(y_true, pred, zero_division=0)),
        "f1": float(f1_score(y_true, pred, zero_division=0)),
    }
    if len(np.unique(y_true)) == 2:
        out["roc_auc"] = float(roc_auc_score(y_true, proba))
        out["pr_auc"] = float(average_precision_score(y_true, proba))
        top = np.argsort(-proba)[: max(1, len(proba) // 10)]
        out["precision_top_decile"] = float(np.mean(y_true[top]))
        out["lift_top_decile"] = float(np.mean(y_true[top]) / max(np.mean(y_true), 1e-9))
    return out


def train_model(paths: Paths | None = None) -> dict:
    paths = paths or default_paths()
    con = duckdb.connect(str(paths.warehouse_path), read_only=True)
    try:
        df = con.execute("SELECT * FROM mart_delivery_features").df()
    finally:
        con.close()
    if df.empty:
        raise ValueError("mart_delivery_features kosong; jalankan stage load terlebih dahulu.")

    df[CAT_FEATURES] = df[CAT_FEATURES].fillna("unknown").astype(str)
    df[NUM_FEATURES] = df[NUM_FEATURES].astype("float64")
    train, test = temporal_split(df)
    x_train, y_train = train[NUM_FEATURES + CAT_FEATURES], train[TARGET].astype(int).to_numpy()
    x_test, y_test = test[NUM_FEATURES + CAT_FEATURES], test[TARGET].astype(int).to_numpy()
    if len(np.unique(y_train)) < 2:
        raise ValueError("Data latih hanya memiliki satu kelas; model tidak dapat dilatih.")

    baseline = Pipeline(
        [
            ("prep", _preprocessor(scale=True)),
            ("clf", LogisticRegression(max_iter=1000, class_weight="balanced")),
        ]
    )
    forest = Pipeline(
        [
            ("prep", _preprocessor(scale=False)),
            (
                "clf",
                RandomForestClassifier(
                    n_estimators=200,
                    max_depth=12,
                    min_samples_leaf=5,
                    class_weight="balanced_subsample",
                    n_jobs=2,
                    random_state=RANDOM_STATE,
                ),
            ),
        ]
    )
    results = {"train_rows": len(train), "test_rows": len(test)}
    fitted = {}
    for name, model in {"logistic_regression": baseline, "random_forest": forest}.items():
        model.fit(x_train, y_train)
        proba = model.predict_proba(x_test)[:, 1]
        results[name] = _metrics(y_test, proba)
        fitted[name] = model
        log.info("Metrik %s: %s", name, results[name])

    paths.model_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(fitted["random_forest"], paths.model_dir / "delivery_late_rf.joblib")

    rf = fitted["random_forest"]
    names = rf.named_steps["prep"].get_feature_names_out()
    importance = (
        pd.DataFrame({"feature": names, "importance": rf.named_steps["clf"].feature_importances_})
        .sort_values("importance", ascending=False)
        .head(20)
    )
    paths.report_dir.mkdir(parents=True, exist_ok=True)
    importance.to_csv(paths.report_dir / "feature_importance.csv", index=False)
    (paths.report_dir / "model_metrics.json").write_text(json.dumps(results, indent=2))

    preds = pd.concat(
        [
            pd.DataFrame(
                {
                    "order_id": train["order_id"].to_numpy(),
                    "split": "train",
                    "predicted_proba": rf.predict_proba(x_train)[:, 1],
                    "actual": y_train,
                }
            ),
            pd.DataFrame(
                {
                    "order_id": test["order_id"].to_numpy(),
                    "split": "test",
                    "predicted_proba": rf.predict_proba(x_test)[:, 1],
                    "actual": y_test,
                }
            ),
        ],
        ignore_index=True,
    )
    con = duckdb.connect(str(paths.warehouse_path))
    try:
        con.register("preds_df", preds)
        con.execute(
            "CREATE OR REPLACE TABLE analytics_delivery_predictions AS SELECT * FROM preds_df"
        )
    finally:
        con.close()
    return results
