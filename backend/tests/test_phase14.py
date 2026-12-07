"""Phase 14 smoke: paths, modest load, and the controls that must stay closed."""

from __future__ import annotations

import io
import time

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.test import Client, override_settings
from PIL import Image

from apps.accounts.legal import go_live_flags, vendor_scripts
from apps.api.bulk import start_job
from apps.codes.matrix import encode_matrix
from apps.codes.provisional import load_provisional
from apps.redirect.safety import check_url, reset_resolver, set_resolver
from infrastructure.inspect import BuiltinInspector, ExternalInspector
from infrastructure.logging import redact_text
from infrastructure.ratelimit import reset_counters
from tests.test_accounts import PASSWORD, active_user, post, sign_in

PUBLIC = "https://example.com/a"


def _png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (8, 8), "white").save(buffer, "PNG")
    return buffer.getvalue()


@pytest.mark.django_db
def test_prelaunch_pages_stay_unindexed_and_support_stores_nothing():
    from django.conf import settings

    assert settings.PUBLIC_INDEX is False
    assert settings.SUPPORT_INTAKE is False
    landing = Client().get("/")
    assert landing["X-Robots-Tag"] == "noindex, nofollow"
    robots = Client().get("/robots.txt").content.decode()
    assert "Disallow: /" in robots
    assert "/legal/privacy/" in Client().get("/sitemap.xml").content.decode()
    status = Client().get("/status/")
    assert status.status_code == 200
    text = status.content.decode()
    assert "Публичной витрины статуса нет" in text
    assert "Хранилище:" in text
    closed = Client().post("/support/", {"device": "phone", "os": "os", "note": "x"})
    assert closed.status_code == 403
    assert "не сохранён" in closed.content.decode()
    flags = go_live_flags()
    assert flags["publicSignup"] is False
    assert flags["analyticsCollection"] is False
    assert flags["paymentsEnabled"] is False
    assert flags["siteCounters"] is False
    assert flags["dataRegion"] == ""
    assert vendor_scripts() == []
    provisional = load_provisional()
    assert provisional["licenseId"] == ""
    assert provisional["publicIndex"] is False
    assert provisional["supportIntake"] is False
    assert provisional["loadThresholdsApproved"] is False
    assert provisional["loadSmoke"]["generateMaxMs"] == 0
    assert provisional["loadSmoke"]["redirectMaxMs"] == 0


@pytest.mark.django_db
@override_settings(SUPPORT_INTAKE=True)
def test_support_intake_stores_a_png_only_when_enabled(monkeypatch):
    stored: list[str] = []

    class _Memory:
        def put(self, key, data, content_type):
            stored.append(key)
            return key

    monkeypatch.setattr(
        "infrastructure.storage.storage_from_settings",
        lambda: _Memory(),
    )
    response = Client().post(
        "/support/",
        data={"device": "pixel", "os": "android", "note": "edge", "code": _png_file()},
    )
    assert response.status_code == 200
    assert stored
    assert stored[0].startswith("support/")


def _png_file():
    from django.core.files.uploadedfile import SimpleUploadedFile

    return SimpleUploadedFile("code.png", _png(), content_type="image/png")


@pytest.fixture
def public_dns():
    set_resolver(lambda _host: ["93.184.216.34"])
    yield
    reset_resolver()


@pytest.mark.django_db
def test_render_dynamic_redirect_and_cabinet(public_dns):
    rendered = Client().post(
        "/api/v1/render",
        data={"kind": "url", "fields": {"url": "example.com/z"}, "format": "svg"},
        content_type="application/json",
    )
    assert rendered.status_code == 200
    assert b"<svg" in rendered.content
    active_user()
    client, token = sign_in()
    created = post(
        client,
        "/api/v1/codes",
        {"title": "Путь", "kind": "url", "payload": PUBLIC, "mode": "dynamic"},
        token,
    )
    assert created.status_code == 200
    body = created.json()
    assert Client().get(f"/r/{body['key']}")["Location"] == PUBLIC
    changed = post(
        client,
        f"/api/v1/codes/{body['id']}/destination",
        {"url": "https://example.com/b"},
        token,
    )
    assert changed.status_code == 200
    assert Client().get(f"/r/{body['key']}")["Location"] == "https://example.com/b"
    listed = client.get("/api/v1/codes")
    assert listed.status_code == 200
    assert body["id"] in listed.content.decode()


@pytest.mark.django_db
def test_modest_load_smoke_does_not_treat_zero_as_an_approved_slo(public_dns):
    from django.conf import settings

    smoke = load_provisional()["loadSmoke"]
    assert settings.BULK_ROW_LIMIT == 0
    started = time.perf_counter()
    for index in range(int(smoke["generateCount"])):
        encoded = encode_matrix(f"https://example.com/{index}")
        assert encoded["modules"]
    generate_ms = (time.perf_counter() - started) * 1000
    assert smoke["generateMaxMs"] == 0
    assert generate_ms < 60_000
    user = active_user()
    client, token = sign_in()
    created = post(
        client,
        "/api/v1/codes",
        {"title": "Нагрузка", "kind": "url", "payload": PUBLIC, "mode": "dynamic"},
        token,
    ).json()
    started = time.perf_counter()
    for _ in range(int(smoke["redirectCount"])):
        assert Client().get(f"/r/{created['key']}").status_code == 302
    assert smoke["redirectMaxMs"] == 0
    assert (time.perf_counter() - started) * 1000 < 60_000
    rows = ["title,kind,payload"]
    rows.extend(
        f"row-{index},url,https://example.com/bulk-{index}"
        for index in range(int(smoke["bulkRows"]))
    )
    with override_settings(BULK_ROW_LIMIT=int(smoke["bulkRows"])):
        job = start_job(user, "\n".join(rows) + "\n", {})
    assert job != "limit_unset"
    assert job.status == "done"
    assert job.total == int(smoke["bulkRows"])


def test_security_controls_still_hold():
    page = Client().get("/robots.txt")
    assert page["X-Content-Type-Options"] == "nosniff"
    assert page["X-Frame-Options"] == "DENY"
    assert "frame-ancestors 'none'" in page["Content-Security-Policy"]
    for raw in ("http://127.0.0.1/", "file:///etc/passwd", "http://169.254.169.254/"):
        with pytest.raises(ValueError):
            check_url(raw)
    assert "Hidden" not in redact_text("BEGIN:VCARD\nFN:Hidden\nEND:VCARD")
    with pytest.raises(ValueError):
        BuiltinInspector().scan(b"not-a-png", "image/png")
    with pytest.raises(ImproperlyConfigured):
        ExternalInspector()
    reset_counters()
    rules = '{"robots": {"path_prefix": "/robots.txt", "limit": 1, "window_seconds": 60}}'
    with override_settings(RATELIMIT_RULES=rules):
        reset_counters()
        assert Client().get("/robots.txt").status_code == 200
        blocked = Client().get("/robots.txt")
    assert blocked.status_code == 429
    assert blocked.json()["code"] == "rate_limited"


def test_signup_stays_closed():
    response = Client().post(
        "/api/v1/auth/register",
        data={"email": "phase14@example.com", "password": PASSWORD},
        content_type="application/json",
    )
    assert response.status_code == 403
