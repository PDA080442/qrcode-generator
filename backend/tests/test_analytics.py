"""Analytics stays off by default. The flag turns the same numbers on for tests."""

from datetime import timedelta

import pytest
from django.test import Client, override_settings
from django.utils import timezone

from apps.analytics.collect import purge_raw, rollup
from apps.analytics.models import ClickEvent, GpsFix, ScanAggregate, ScanEvent, ShowcaseDay
from apps.analytics.utm import metrika_preset
from apps.redirect.safety import reset_resolver, set_resolver
from tests.test_accounts import active_user, post, sign_in

PUBLIC = "https://example.com/a"


@pytest.fixture(autouse=True)
def _resolver():
    set_resolver(lambda host: ["93.184.216.34"])
    yield
    reset_resolver()


def _dynamic(client, token, **extra):
    body = {"title": "Ссылка", "kind": "url", "payload": PUBLIC, "mode": "dynamic"}
    body.update(extra)
    response = post(client, "/api/v1/codes", body, token)
    assert response.status_code == 200, response.content
    return response.json()


@pytest.mark.django_db
def test_collection_is_off_and_signup_stays_closed():
    from django.conf import settings

    assert settings.ANALYTICS_COLLECTION is False
    assert settings.SHOWCASE_COUNTER is False
    assert settings.SCAN_IP_MODE == "none"
    assert settings.SCAN_RETENTION_DAYS == 0
    assert settings.GEO_SOURCE == "none"
    assert settings.PUBLIC_SIGNUP is False
    active_user()
    client, token = sign_in()
    created = _dynamic(client, token)
    assert Client().get(f"/r/{created['key']}").status_code == 302
    assert ScanEvent.objects.count() == 0
    assert ShowcaseDay.objects.count() == 0
    home = Client().get("/")
    assert "googletagmanager" not in home.content.decode()
    assert "mc.yandex" not in home.content.decode()


@pytest.mark.django_db
@override_settings(ANALYTICS_COLLECTION=True, SCAN_IP_MODE="none")
def test_duplicates_bots_owner_and_a_disabled_code():
    active_user()
    client, token = sign_in()
    created = _dynamic(client, token)
    key = created["key"]
    assert Client().get(f"/r/{key}").status_code == 302
    assert Client().get(f"/r/{key}").status_code == 302
    assert ScanEvent.objects.count() == 1
    bot = Client().get(f"/r/{key}", HTTP_USER_AGENT="Googlebot/2.1")
    assert bot.status_code == 302
    assert ScanEvent.objects.count() == 1
    owner = client.get(f"/r/{key}")
    assert owner.status_code == 302
    assert ScanEvent.objects.count() == 1
    stopped = post(
        client, f"/api/v1/codes/{created['id']}/destination", {"status": "disabled"}, token
    )
    assert stopped.status_code == 200
    assert Client().get(f"/r/{key}").status_code == 403
    assert ScanEvent.objects.count() == 1
    row = ScanEvent.objects.get()
    assert row.ip_token == ""
    assert "127.0.0.1" not in row.ip_token


@pytest.mark.django_db
@override_settings(ANALYTICS_COLLECTION=True, SCAN_DEDUPE_SECONDS=60)
def test_unique_count_matches_the_csv_and_the_pdf():
    active_user()
    client, token = sign_in()
    created = _dynamic(client, token)
    path = f"/r/{created['key']}"
    from apps.analytics import collect

    original = collect.timezone.now
    first = timezone.now() - timedelta(minutes=10)
    collect.timezone.now = lambda: first
    try:
        assert Client().get(path, REMOTE_ADDR="93.184.216.10").status_code == 302
        collect.timezone.now = lambda: first + timedelta(minutes=2)
        assert Client().get(path, REMOTE_ADDR="93.184.216.10").status_code == 302
        collect.timezone.now = lambda: first + timedelta(minutes=4)
        assert Client().get(path, REMOTE_ADDR="8.8.8.8").status_code == 302
    finally:
        collect.timezone.now = original
    body = client.get("/api/v1/analytics/summary").json()
    assert body["collection"] is True
    assert body["method"] == "daily-hash"
    assert body["scans"]["total"] == 3
    assert body["scans"]["unique"] == 2
    exported = client.get("/api/v1/analytics/export?format=csv")
    text = exported.content.decode()
    assert "scans,,3,2" in text
    pdf = client.get("/api/v1/analytics/export?format=pdf").content
    assert b"scans 3" in pdf
    assert b"unique 2" in pdf
    short = post(
        client,
        "/api/v1/links",
        {
            "slug": "camp-link",
            "url": PUBLIC,
            "utm": {"utm_source": "sheet", "utm_campaign": "spring"},
        },
        token,
    )
    assert short.status_code == 200
    assert Client().get("/s/camp-link").status_code == 302
    assert ClickEvent.objects.count() == 1
    assert ScanEvent.objects.filter(ident="camp-link").count() == 0
    clicks = client.get("/api/v1/analytics/summary").json()["clicks"]
    assert clicks["total"] == 1


@pytest.mark.django_db
@override_settings(ANALYTICS_COLLECTION=True, GEO_SOURCE="local", SCAN_IP_MODE="hash")
def test_local_geo_does_not_leave_the_machine_and_hash_hides_the_address():
    active_user()
    client, token = sign_in()
    created = _dynamic(client, token)

    def explode(*_args, **_kwargs):
        raise AssertionError("network")

    import urllib.request

    original = urllib.request.urlopen
    urllib.request.urlopen = explode
    try:
        response = Client().get(f"/r/{created['key']}", REMOTE_ADDR="93.184.216.34")
    finally:
        urllib.request.urlopen = original
    assert response.status_code == 302
    row = ScanEvent.objects.get()
    assert row.country == "us"
    assert row.ip_token
    assert "93.184.216.34" not in row.ip_token


@pytest.mark.django_db
@override_settings(ANALYTICS_COLLECTION=True, SCAN_RETENTION_DAYS=1, AGGREGATE_RETENTION_DAYS=0)
def test_raw_events_past_the_retention_window_are_deleted():
    active_user()
    client, token = sign_in()
    created = _dynamic(client, token)
    from apps.analytics import collect

    original = collect.timezone.now
    old = timezone.now() - timedelta(days=10)
    collect.timezone.now = lambda: old
    try:
        assert Client().get(f"/r/{created['key']}").status_code == 302
    finally:
        collect.timezone.now = original
    assert rollup(old.date()) == 1
    assert purge_raw() == 1
    assert ScanEvent.objects.count() == 0
    assert ScanAggregate.objects.count() == 1


@pytest.mark.django_db
@override_settings(ANALYTICS_COLLECTION=True)
def test_gps_requires_consent_and_the_redirect_does_not_ask():
    active_user()
    client, token = sign_in()
    created = _dynamic(client, token)
    key = created["key"]
    refused = Client().post(f"/r/{key}/place", {"lat": "55.75", "lng": "37.62"})
    assert refused.status_code == 403
    assert GpsFix.objects.count() == 0
    with override_settings(ANALYTICS_COLLECTION=False):
        closed = Client().post(
            f"/r/{key}/place", {"consent": "yes", "lat": "55.75", "lng": "37.62"}
        )
    assert closed.status_code == 403
    assert GpsFix.objects.count() == 0
    fence = post(
        client,
        "/api/v1/analytics/fences",
        {"ident": key, "lat": "55.75", "lng": "37.62", "radius": 1000, "url": PUBLIC},
        token,
    )
    assert fence.status_code == 200, fence.content
    blocked = post(
        client,
        "/api/v1/analytics/fences",
        {"ident": key, "lat": "55.75", "lng": "37.62", "radius": 1000, "url": "http://127.0.0.1/"},
        token,
    )
    assert blocked.status_code == 422
    saved = Client().post(f"/r/{key}/place", {"consent": "yes", "lat": "55.75", "lng": "37.62"})
    assert saved.status_code == 302
    assert saved["Location"] == PUBLIC
    assert GpsFix.objects.count() == 1
    assert GpsFix.objects.get().consent is True
    assert Client().get(f"/r/{key}").status_code == 302
    assert GpsFix.objects.count() == 1


@pytest.mark.django_db
@override_settings(
    ANALYTICS_COLLECTION=True,
    SHOWCASE_COUNTER=True,
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
)
def test_showcase_is_separate_and_unsubscribe_stops_mail():
    from django.core import mail

    active_user()
    client, token = sign_in()
    assert Client().get("/").status_code == 200
    assert ShowcaseDay.objects.get().hits == 1
    assert ScanEvent.objects.count() == 0
    saved = post(client, "/api/v1/analytics/notify", {"digest": "daily", "alertMin": 1}, token)
    assert saved.status_code == 200
    created = _dynamic(client, token)
    assert Client().get(f"/r/{created['key']}").status_code == 302
    assert len(mail.outbox) == 1
    assert "/n/" in mail.outbox[0].body
    link = mail.outbox[0].body.split("/n/", 1)[1].strip()
    assert Client().get(f"/n/{link}").status_code == 200
    mail.outbox.clear()
    from apps.analytics.notify import send_due_digests

    assert send_due_digests() == 0
    assert mail.outbox == []


@pytest.mark.django_db
@override_settings(ANALYTICS_COLLECTION=True, SCAN_DEDUPE_SECONDS=1)
def test_a_short_write_profile_keeps_every_distinct_event():
    active_user()
    client, token = sign_in()
    created = _dynamic(client, token)
    from apps.analytics import collect

    original = collect.timezone.now
    start = timezone.now()
    try:
        for index in range(40):
            collect.timezone.now = lambda index=index: start + timedelta(minutes=index)
            address = f"93.184.{index % 200}.10"
            assert Client().get(f"/r/{created['key']}", REMOTE_ADDR=address).status_code == 302
    finally:
        collect.timezone.now = original
    assert ScanEvent.objects.count() == 40


def test_metrika_preset_has_no_vendor_identifier():
    preset = metrika_preset("spring", "poster", "qrcode")
    assert preset == {
        "utm_medium": "qrcode",
        "utm_campaign": "spring",
        "utm_content": "poster",
    }
    assert "yqrid" not in str(preset)


@pytest.mark.django_db
def test_events_table_is_partitioned():
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute("SELECT relkind FROM pg_class WHERE relname = %s", ["scan_events"])
        assert cursor.fetchone()[0] == "p"
        cursor.execute("SELECT relkind FROM pg_class WHERE relname = %s", ["click_events"])
        assert cursor.fetchone()[0] == "p"
