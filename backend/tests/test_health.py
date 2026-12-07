import pytest
from django.test import Client


@pytest.mark.django_db
def test_healthz_ok_and_metrics_hook():
    response = Client().get("/healthz")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["checks"]["database"] == "ok"
    assert body["version"]
    assert "password" not in response.content.decode().lower()
    metrics = Client().get("/metrics")
    assert metrics.status_code == 200
    assert "qr_http_requests_total" in metrics.content.decode()
    assert metrics["X-Robots-Tag"] == "noindex, nofollow"


@pytest.mark.django_db
def test_healthz_hides_database_errors(monkeypatch):
    from infrastructure import health

    monkeypatch.setattr(health, "database_is_up", lambda: False)
    response = Client().get("/healthz")
    assert response.status_code == 503
    assert response.json()["status"] == "unavailable"
    assert "super-secret" not in response.content.decode()


def test_database_failure_is_not_logged_with_the_exception(caplog):
    from infrastructure.health import database_is_up

    caplog.set_level("ERROR", logger="qr.health")
    # Force a failure without letting the driver message reach the log record body.
    from django.db import connection

    original = connection.ensure_connection

    def explode():
        raise RuntimeError("password=super-secret BEGIN:VCARD\nFN:Hidden\nEND:VCARD")

    connection.ensure_connection = explode
    try:
        assert database_is_up() is False
    finally:
        connection.ensure_connection = original
    text = "\n".join(caplog.messages)
    assert "super-secret" not in text
    assert "Hidden" not in text
