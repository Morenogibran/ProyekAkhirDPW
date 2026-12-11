"""Uji integritas DAG. Dilewati otomatis bila Apache Airflow tidak terpasang."""

from pathlib import Path

import pytest

pytest.importorskip("airflow")

from airflow.models import DagBag  # noqa: E402

DAG_DIR = Path(__file__).resolve().parents[2] / "dags"
EXPECTED_ORDER = [
    "ingest",
    "validate",
    "transform",
    "load_warehouse",
    "dq_checks",
    "eda",
    "train_model",
    "notify_success",
]


@pytest.fixture(scope="module")
def dag():
    bag = DagBag(dag_folder=str(DAG_DIR), include_examples=False)
    assert not bag.import_errors, bag.import_errors
    return bag.get_dag("olist_delivery_pipeline")


def test_dag_loaded_with_expected_tasks(dag):
    assert dag is not None
    assert [t.task_id for t in dag.topological_sort()] == EXPECTED_ORDER


def test_dependencies_form_a_linear_chain(dag):
    for upstream, downstream in zip(EXPECTED_ORDER, EXPECTED_ORDER[1:], strict=False):
        assert downstream in dag.get_task(upstream).downstream_task_ids


def test_failure_handling_and_schedule(dag):
    assert dag.catchup is False
    assert dag.max_active_runs == 1
    assert dag.default_args["retries"] >= 1
    assert callable(dag.default_args["on_failure_callback"])
    assert {"simulate_failure", "full_refresh"} <= set(dag.params)
