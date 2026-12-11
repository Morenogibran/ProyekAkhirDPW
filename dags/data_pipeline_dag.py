"""DAG Airflow: pipeline prediksi keterlambatan pengiriman Olist.

ingest -> validate -> transform -> load_warehouse -> dq_checks
-> eda -> train_model -> notify_success

Manual : airflow dags trigger olist_delivery_pipeline
         airflow dags trigger olist_delivery_pipeline --conf '{"simulate_failure": true}'
Terjadwal: setiap hari 02:00 WIB (catchup dimatikan).
"""

from __future__ import annotations

from datetime import timedelta

import pendulum
from airflow import DAG
from airflow.models.param import Param
from airflow.operators.python import PythonOperator

from src.monitoring.alerts import airflow_failure_callback

default_args = {
    "owner": "data-engineer",
    "retries": 1,
    "retry_delay": timedelta(seconds=30),
    "on_failure_callback": airflow_failure_callback,
}


def _ingest(**context):
    from src.ingestion.ingest import ingest_all

    return ingest_all(full_refresh=bool(context["params"].get("full_refresh")))


def _validate(**context):
    from src.validation.validator import validate_all

    summary = validate_all(simulate_failure=bool(context["params"].get("simulate_failure")))
    return {t: s["rows_rejected"] for t, s in summary.items()}


def _transform(**_):
    from src.transformation.transform import transform_all

    return transform_all()


def _load(**_):
    from src.transformation.warehouse import build_warehouse

    return build_warehouse()


def _dq_checks(**_):
    from src.validation.warehouse_checks import run_warehouse_checks

    results = run_warehouse_checks()
    return {"checks": len(results), "failed": sum(not r["passed"] for r in results)}


def _eda(**_):
    from src.analytics.eda import run_eda

    return run_eda()["overall"]


def _train(**_):
    from src.modeling.train import train_model

    metrics = train_model()
    return {k: metrics["random_forest"].get(k) for k in ("roc_auc", "pr_auc", "recall")}


def _notify_success(ti, **_):
    from src.monitoring.alerts import notify_success

    notify_success({"model": ti.xcom_pull(task_ids="train_model")})


with DAG(
    dag_id="olist_delivery_pipeline",
    description="Pipeline end-to-end Olist: ingest -> validasi -> DW -> model keterlambatan",
    start_date=pendulum.datetime(2024, 1, 1, tz="Asia/Jakarta"),
    schedule="0 2 * * *",
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    params={
        "simulate_failure": Param(False, type="boolean", description="Rusak data di memori"),
        "full_refresh": Param(False, type="boolean", description="Ingest ulang dari nol"),
    },
    tags=["olist", "final-project"],
) as dag:
    ingest = PythonOperator(task_id="ingest", python_callable=_ingest)
    validate = PythonOperator(task_id="validate", python_callable=_validate)
    transform = PythonOperator(task_id="transform", python_callable=_transform)
    load_warehouse = PythonOperator(task_id="load_warehouse", python_callable=_load)
    dq_checks = PythonOperator(task_id="dq_checks", python_callable=_dq_checks)
    eda = PythonOperator(task_id="eda", python_callable=_eda)
    train_model = PythonOperator(task_id="train_model", python_callable=_train)
    notify = PythonOperator(task_id="notify_success", python_callable=_notify_success)

    ingest >> validate >> transform >> load_warehouse >> dq_checks >> eda >> train_model >> notify
