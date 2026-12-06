import pytest
from django.test import Client, override_settings

from infrastructure.messages import translate
from infrastructure.ratelimit import reset_counters

RULES = '{"api": {"path_prefix": "/api/", "limit": 2, "window_seconds": 60}}'


@pytest.mark.django_db
@override_settings(RATELIMIT_RULES=RULES, RATELIMIT_BACKEND="memory")
def test_configured_limit_returns_429_with_the_error_envelope():
    reset_counters()
    client = Client()
    assert client.get("/api/v1/meta").status_code == 200
    assert client.get("/api/v1/meta").status_code == 200
    blocked = client.get("/api/v1/meta")
    assert blocked.status_code == 429
    assert int(blocked["Retry-After"]) >= 1
    body = blocked.json()
    assert body["code"] == "rate_limited"
    assert body["message"] == translate("ru", "errors.rate_limited")
    assert blocked["X-Content-Type-Options"] == "nosniff"
    health = client.get("/healthz")
    assert health.status_code == 200


@pytest.mark.django_db
def test_empty_rules_do_not_limit():
    client = Client()
    for _ in range(5):
        assert client.get("/api/v1/meta").status_code == 200


def test_invalid_rules_are_rejected():
    from django.core.exceptions import ImproperlyConfigured

    from infrastructure.ratelimit import parse_rules

    with pytest.raises(ImproperlyConfigured):
        parse_rules("[]")
    assert parse_rules("") == []
    assert parse_rules("{}") == []
