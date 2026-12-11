"""Alerting: log selalu ditulis; webhook Discord dikirim jika DISCORD_WEBHOOK_URL diset."""

from __future__ import annotations

import logging
import os

import requests

log = logging.getLogger(__name__)


def send_alert(message: str, level: str = "ERROR") -> bool:
    """Kirim notifikasi. Kembalikan True jika webhook berhasil dipanggil."""
    getattr(log, level.lower(), log.error)("ALERT: %s", message)
    webhook = os.getenv("DISCORD_WEBHOOK_URL", "").strip()
    if not webhook:
        return False
    try:
        resp = requests.post(
            webhook, json={"content": f"**[{level}]** {message}"[:1900]}, timeout=10
        )
        resp.raise_for_status()
        return True
    except requests.RequestException as exc:  # alert tidak boleh menggagalkan pipeline
        log.warning("Gagal mengirim webhook: %s", exc)
        return False


def format_failure_message(context: dict) -> str:
    ti = context.get("task_instance")
    dag_id = getattr(ti, "dag_id", "?")
    task_id = getattr(ti, "task_id", "?")
    run_id = context.get("run_id", "?")
    try_number = getattr(ti, "try_number", "?")
    exception = context.get("exception")
    log_url = getattr(ti, "log_url", "")
    return (
        f"Pipeline gagal | dag={dag_id} task={task_id} run={run_id} "
        f"percobaan={try_number}\nError: {exception}\nLog: {log_url}"
    )


def airflow_failure_callback(context: dict) -> None:
    send_alert(format_failure_message(context), level="ERROR")


def notify_success(summary: dict) -> None:
    send_alert(f"Pipeline sukses. Ringkasan: {summary}", level="INFO")
