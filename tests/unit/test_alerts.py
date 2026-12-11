from types import SimpleNamespace

from src.monitoring import alerts


def test_no_webhook_means_log_only(monkeypatch):
    monkeypatch.delenv("DISCORD_WEBHOOK_URL", raising=False)
    called = []
    monkeypatch.setattr(alerts.requests, "post", lambda *a, **k: called.append(1))
    assert alerts.send_alert("tes") is False
    assert called == []


def test_webhook_is_called_when_configured(monkeypatch):
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "https://example.invalid/webhook")
    captured = {}

    def fake_post(url, json, timeout):
        captured.update(url=url, json=json)
        return SimpleNamespace(raise_for_status=lambda: None)

    monkeypatch.setattr(alerts.requests, "post", fake_post)
    assert alerts.send_alert("halo", level="ERROR") is True
    assert "halo" in captured["json"]["content"]


def test_webhook_failure_does_not_raise(monkeypatch):
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "https://example.invalid/webhook")

    def boom(*a, **k):
        raise alerts.requests.ConnectionError("down")

    monkeypatch.setattr(alerts.requests, "post", boom)
    assert alerts.send_alert("tes") is False


def test_failure_message_contains_task_and_error():
    ti = SimpleNamespace(dag_id="d", task_id="validate", try_number=2, log_url="http://log")
    msg = alerts.format_failure_message(
        {"task_instance": ti, "run_id": "manual__1", "exception": ValueError("rusak")}
    )
    assert "validate" in msg and "rusak" in msg and "manual__1" in msg
