"""Public API, keys, webhooks, bulk, and connectors."""

import hashlib
import hmac
import io
import json
import zipfile

import pytest
from django.test import Client, override_settings

from apps.analytics.models import ScanEvent
from apps.api.access import digest
from apps.api.hooks import clear_sent, fail_next, sent
from apps.api.models import ApiKey, IdempotencyRecord, IntegrationAccount, WebhookDelivery
from apps.codes.models import QrCode
from apps.orgs.models import AuditLog
from apps.redirect.safety import reset_resolver, set_resolver
from infrastructure.ratelimit import reset_counters
from infrastructure.secretbox import open_box
from tests.test_accounts import PASSWORD, active_user, post, sign_in

PUBLIC = "https://example.com/menu"
HOOK = "https://8.8.8.8/hook"


@pytest.fixture(autouse=True)
def _resolver():
    set_resolver(lambda host: ["93.184.216.34"])
    clear_sent()
    fail_next(0)
    reset_counters()
    yield
    reset_resolver()
    clear_sent()
    fail_next(0)
    reset_counters()


def _bearer(client, path, token, body=None, **extra):
    headers = {"HTTP_AUTHORIZATION": f"Bearer {token}"}
    headers.update(extra)
    if body is None:
        return client.get(path, **headers)
    return client.post(
        path,
        data=json.dumps(body),
        content_type="application/json",
        **headers,
    )


def _key(client, csrf, scopes, organization=None):
    created = post(
        client,
        "/api/v1/developer/keys",
        {"name": "ci", "scopes": scopes, "organization": organization},
        csrf,
    )
    assert created.status_code == 200, created.content
    return created.json()


@pytest.mark.django_db
def test_flags_stay_closed_and_openapi_lists_the_rest_api():
    from django.conf import settings

    assert settings.PUBLIC_SIGNUP is False
    assert settings.ANALYTICS_COLLECTION is False
    assert settings.API_RATE_LIMIT == 0
    assert settings.BULK_ROW_LIMIT == 0
    schema = Client().get("/api/v1/openapi.json")
    assert schema.status_code == 200
    dumped = json.dumps(schema.json())
    assert "/rest/codes" in dumped
    assert "/developer/keys" in dumped
    guide = Client().get("/api/v1/guide/")
    assert "Idempotency-Key" in guide.content.decode()
    limits = Client().get("/limits/")
    assert limits.status_code == 200
    assert limits["X-Robots-Tag"] == "noindex, nofollow"
    assert "не задан" in limits.content.decode()
    errors = Client().get("/errors/")
    assert errors.status_code == 200
    assert errors["X-Robots-Tag"] == "noindex, nofollow"
    robots = Client().get("/robots.txt").content.decode()
    assert "Disallow: /limits/" in robots
    assert "/limits/" not in Client().get("/sitemap.xml").content.decode()


@pytest.mark.django_db
def test_key_is_shown_once_hashed_and_scoped():
    active_user()
    client, csrf = sign_in()
    issued = _key(client, csrf, ["codes:read"])
    token = issued["token"]
    assert token.startswith("qr_")
    listed = client.get("/api/v1/developer/keys")
    assert token not in listed.content.decode()
    stored = ApiKey.objects.get()
    assert stored.key_hash == digest(token)
    assert token not in stored.key_hash
    denied = _bearer(client, "/api/v1/rest/links", token)
    assert denied.status_code == 403
    stats = _bearer(client, "/api/v1/rest/stats", token)
    assert stats.status_code == 403
    created = _bearer(
        client,
        "/api/v1/rest/codes",
        token,
        {"title": "Cafe", "kind": "url", "payload": PUBLIC},
    )
    assert created.status_code == 403
    reading = _bearer(client, "/api/v1/rest/codes", token)
    assert reading.status_code == 200
    usage = client.get(f"/api/v1/developer/keys/{issued['id']}/usage")
    assert usage.status_code == 200
    assert token not in usage.content.decode()
    assert any(row["path"] == "/api/v1/rest/codes" for row in usage.json())
    revoked = post(client, f"/api/v1/developer/keys/{issued['id']}/revoke", {}, csrf)
    assert revoked.status_code == 200
    assert _bearer(client, "/api/v1/rest/codes", token).status_code == 401
    bare = Client().post(
        "/api/v1/developer/keys",
        data=json.dumps({"name": "x", "scopes": ["codes:read"]}),
        content_type="application/json",
    )
    assert bare.status_code == 403
    stranger = Client()
    missing = stranger.get("/api/v1/rest/codes", HTTP_AUTHORIZATION="Bearer qr_missing")
    assert missing.status_code == 401


@pytest.mark.django_db
def test_idempotency_dynamic_password_expiry_and_ssrf():
    active_user()
    client, csrf = sign_in()
    token = _key(client, csrf, ["codes:read", "codes:write", "links:write"])["token"]
    body = {
        "title": "Door",
        "kind": "url",
        "mode": "dynamic",
        "destination": PUBLIC,
        "password": "gate-pass",
        "expiresAt": "2030-01-01T00:00:00+00:00",
    }
    first = _bearer(client, "/api/v1/rest/codes", token, body, HTTP_IDEMPOTENCY_KEY="same-key-1")
    assert first.status_code == 200, first.content
    assert first.json()["hasPassword"] is True
    assert first.json()["expiresAt"].startswith("2030-01-01")
    assert "gate-pass" not in first.content.decode()
    again = _bearer(client, "/api/v1/rest/codes", token, body, HTTP_IDEMPOTENCY_KEY="same-key-1")
    assert again.status_code == 200
    assert again.json()["id"] == first.json()["id"]
    assert QrCode.objects.count() == 1
    other = dict(body)
    other["title"] = "Other"
    clash = _bearer(client, "/api/v1/rest/codes", token, other, HTTP_IDEMPOTENCY_KEY="same-key-1")
    assert clash.status_code == 409
    stored = json.dumps(IdempotencyRecord.objects.get().response)
    assert "gate-pass" not in stored
    private = _bearer(
        client,
        "/api/v1/rest/codes",
        token,
        {"title": "Local", "kind": "url", "mode": "dynamic", "destination": "http://127.0.0.1/x"},
    )
    assert private.status_code == 422
    assert private.json()["fields"]["request"] == "address"
    link = _bearer(
        client,
        "/api/v1/rest/links",
        token,
        {"slug": "cafe", "url": "http://169.254.169.254/latest"},
    )
    assert link.status_code == 422
    short = _bearer(
        client,
        "/api/v1/rest/codes",
        token,
        {
            "title": "Short",
            "kind": "url",
            "mode": "dynamic",
            "destination": PUBLIC,
            "password": "no",
        },
    )
    assert short.status_code == 422
    assert short.json()["fields"]["request"] == "password"


@pytest.mark.django_db
@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    MAIL_PROVIDER="locmem",
)
def test_roles_block_a_wider_key():
    from apps.orgs.services import create_org

    owner = active_user("owner@example.com")
    org = create_org(owner, "Cafe")
    client, csrf = sign_in("owner@example.com")
    invited = post(
        client,
        f"/api/v1/orgs/{org.pk}/invites",
        {"email": "observer@example.com", "role": "observer"},
        csrf,
    )
    assert invited.status_code == 200
    from django.core import mail

    from apps.accounts.models import User

    raw = mail.outbox[-1].body.split(": ", 1)[1].split()[0]
    guest = Client()
    assert guest.get("/api/v1/auth/session").status_code == 200
    guest_csrf = guest.cookies["csrftoken"].value
    assert (
        post(
            guest,
            "/api/v1/orgs/invites/accept",
            {"token": raw, "password": PASSWORD},
            guest_csrf,
        ).status_code
        == 200
    )
    observer = User.objects.get(email="observer@example.com")
    signed, observer_csrf = sign_in("observer@example.com")
    refused = post(
        signed,
        "/api/v1/developer/keys",
        {"name": "wide", "scopes": ["codes:write"], "organization": org.pk},
        observer_csrf,
    )
    assert refused.status_code == 403
    issued = _key(signed, observer_csrf, ["codes:read"], org.pk)
    row = ApiKey.objects.get(owner=observer)
    row.scopes = ["codes:read", "codes:write", "projects:write"]
    row.save(update_fields=["scopes"])
    blocked = _bearer(
        signed,
        "/api/v1/rest/codes",
        issued["token"],
        {"title": "Nope", "kind": "url", "payload": PUBLIC},
    )
    assert blocked.status_code == 403
    member_invite = post(
        client,
        f"/api/v1/orgs/{org.pk}/invites",
        {"email": "member@example.com", "role": "member"},
        csrf,
    )
    assert member_invite.status_code == 200
    member_raw = mail.outbox[-1].body.split(": ", 1)[1].split()[0]
    member_client = Client()
    assert member_client.get("/api/v1/auth/session").status_code == 200
    member_csrf = member_client.cookies["csrftoken"].value
    assert (
        post(
            member_client,
            "/api/v1/orgs/invites/accept",
            {"token": member_raw, "password": PASSWORD},
            member_csrf,
        ).status_code
        == 200
    )
    member_session, member_token_csrf = sign_in("member@example.com")
    member_key = _key(
        member_session,
        member_token_csrf,
        ["codes:write", "projects:write", "codes:read"],
        org.pk,
    )
    made = _bearer(
        member_session,
        "/api/v1/rest/codes",
        member_key["token"],
        {"title": "Soup", "kind": "url", "payload": PUBLIC},
    )
    assert made.status_code == 200, made.content
    hidden = _bearer(signed, f"/api/v1/rest/codes/{made.json()['id']}", issued["token"])
    assert hidden.status_code == 200
    project = member_session.post(
        f"/api/v1/rest/projects?organization={org.pk}",
        data=json.dumps({"name": "Menu"}),
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Bearer {member_key['token']}",
    )
    assert project.status_code == 200, project.content
    journal = json.dumps(list(AuditLog.objects.values_list("meta", flat=True)))
    assert member_key["token"] not in journal
    assert "gate-pass" not in journal


@pytest.mark.django_db
@override_settings(ANALYTICS_COLLECTION=True, WEBHOOK_TRANSPORT="memory", WEBHOOK_MAX_ATTEMPTS=3)
def test_scan_webhook_is_signed_and_retries_without_secrets():
    active_user()
    client, csrf = sign_in()
    token = _key(client, csrf, ["codes:write"])["token"]
    created = _bearer(
        client,
        "/api/v1/rest/codes",
        token,
        {
            "title": "Door",
            "kind": "url",
            "mode": "dynamic",
            "destination": PUBLIC,
        },
    )
    assert created.status_code == 200, created.content
    hook = post(
        client,
        "/api/v1/developer/webhooks",
        {"url": HOOK, "events": ["scan.created"]},
        csrf,
    )
    assert hook.status_code == 200, hook.content
    secret = hook.json()["secret"]
    assert secret not in client.get("/api/v1/developer/webhooks").content.decode()
    from apps.api.models import WebhookEndpoint

    assert secret not in WebhookEndpoint.objects.get().secret_seal
    blocked = post(
        client,
        "/api/v1/developer/webhooks",
        {"url": "http://127.0.0.1/hook", "events": ["scan.created"]},
        csrf,
    )
    assert blocked.status_code == 422
    meta = post(
        client,
        "/api/v1/developer/webhooks",
        {"url": "http://169.254.169.254/hook", "events": ["scan.created"]},
        csrf,
    )
    assert meta.status_code == 422
    assert Client().get(f"/r/{created.json()['key']}").status_code == 302
    assert ScanEvent.objects.count() == 1
    deliveries = sent()
    assert deliveries
    body = deliveries[-1]["body"]
    headers = deliveries[-1]["headers"]
    assert b"gate-pass" not in body
    assert b"WIFI:" not in body
    stamp = headers["X-QR-Timestamp"]
    expect = hmac.new(secret.encode(), stamp.encode() + b"." + body, hashlib.sha256).hexdigest()
    assert headers["X-QR-Signature"] == "sha256=" + expect
    listed = client.get(f"/api/v1/developer/webhooks/{hook.json()['id']}/deliveries")
    assert listed.status_code == 200
    assert "gate-pass" not in listed.content.decode()
    assert listed.json()[0]["status"] == "delivered"
    fail_next(1)
    from apps.api.hooks import publish

    publish(QrCode.objects.get().owner_id, "scan.created", {"ident": "again", "password": "nope"})
    pending = WebhookDelivery.objects.filter(status="pending").first()
    assert pending is not None
    assert "password" not in pending.body
    assert "nope" not in json.dumps(pending.body)
    pending.next_at = pending.created_at
    pending.save(update_fields=["next_at"])
    from apps.api.hooks import dispatch_due

    assert dispatch_due() >= 1
    pending.refresh_from_db()
    assert pending.status == "delivered"


@pytest.mark.django_db
def test_webhook_http_transport_does_not_call_a_private_address(monkeypatch):
    called = []

    def boom(self, *args, **kwargs):
        called.append(args)
        raise AssertionError("network")

    monkeypatch.setattr("urllib.request.OpenerDirector.open", boom)
    from apps.api.hooks import _post

    with override_settings(WEBHOOK_TRANSPORT="http"):
        assert _post("http://127.0.0.1/hook", b"{}", {}) == 0
    assert called == []


@pytest.mark.django_db
@override_settings(BULK_ROW_LIMIT=2)
def test_bulk_validates_rows_and_packs_a_zip():
    active_user()
    client, csrf = sign_in()
    closed = post(client, "/api/v1/developer/bulk", {"csv": "title,kind,payload\n"}, csrf)
    with override_settings(BULK_ROW_LIMIT=0):
        unset = post(
            client,
            "/api/v1/developer/bulk",
            {"csv": "title,kind,payload\nA,url,https://example.com/a\n"},
            csrf,
        )
    assert unset.status_code == 422
    assert unset.json()["fields"]["request"] == "limit_unset"
    template = client.get("/api/v1/developer/bulk-template")
    assert template.content.decode().startswith("title,kind,payload")
    too_many = post(
        client,
        "/api/v1/developer/bulk",
        {
            "csv": "title,kind,payload\n"
            "A,url,https://example.com/a\n"
            "B,url,https://example.com/b\n"
            "C,url,https://example.com/c\n"
        },
        csrf,
    )
    assert too_many.status_code == 422
    assert too_many.json()["fields"]["request"] == "limit"
    mixed = post(
        client,
        "/api/v1/developer/bulk",
        {
            "csv": "title,kind,payload\n"
            "A,url,https://example.com/a\n"
            "B,wifi,WIFI:T:WPA;S:net;P:secret;;\n",
            "style": {"foreground": "#112233"},
        },
        csrf,
    )
    assert mixed.status_code == 200, mixed.content
    body = mixed.json()
    assert body["status"] == "done"
    assert body["failed"] == 1
    assert QrCode.objects.get().style["foreground"] == "#112233"
    report = client.get(f"/api/v1/developer/bulk/{body['id']}/errors")
    text = report.content.decode()
    assert "WIFI:" not in text
    assert "secret" not in text
    assert "kind" in text
    archive = client.get(f"/api/v1/developer/bulk/{body['id']}/archive")
    assert archive.status_code == 200
    with zipfile.ZipFile(io.BytesIO(archive.content)) as bundle:
        names = bundle.namelist()
        assert names == ["row-1.svg"]
        assert b"<svg" in bundle.read(names[0])
    assert closed.status_code == 422


@pytest.mark.django_db
def test_connectors_stay_local_and_seal_tokens(monkeypatch):
    called = []

    def boom(self, *args, **kwargs):
        called.append(args)
        raise AssertionError("network")

    monkeypatch.setattr("urllib.request.OpenerDirector.open", boom)
    active_user()
    client, csrf = sign_in()
    catalog = client.get("/api/v1/developer/integrations")
    assert catalog.status_code == 200
    kinds = {item["kind"]: item for item in catalog.json()["catalog"]}
    assert set(kinds) == {
        "zapier",
        "hubspot",
        "make",
        "workato",
        "sheets",
        "slack",
        "canva",
        "meta",
        "ads",
    }
    assert kinds["meta"]["outbound"] is False
    assert kinds["ads"]["legalHold"] is True
    for name in kinds:
        saved = post(
            client,
            "/api/v1/developer/integrations",
            {"kind": name, "name": name, "token": f"secret-{name}"},
            csrf,
        )
        assert saved.status_code == 200, saved.content
        assert f"secret-{name}" not in saved.content.decode()
        checked = post(
            client,
            f"/api/v1/developer/integrations/{saved.json()['id']}/check",
            {},
            csrf,
        )
        assert checked.status_code == 200, checked.content
        assert checked.json()["delivered"] is False
        if name in {"meta", "ads"}:
            assert checked.json()["mode"] == "stub"
        else:
            assert checked.json()["mode"] == "adapter"
    assert called == []
    for row in IntegrationAccount.objects.all():
        assert row.token_seal
        assert "secret-" not in row.token_seal
        assert open_box(row.token_seal).startswith("secret-")
    listed = client.get("/api/v1/developer/integrations")
    assert "secret-" not in listed.content.decode()
    assert "token_seal" not in listed.content.decode()


@pytest.mark.django_db
@override_settings(API_RATE_LIMIT=2, API_RATE_WINDOW=60)
def test_per_key_quota_returns_429():
    active_user()
    client, csrf = sign_in()
    token = _key(client, csrf, ["stats:read"])["token"]
    assert _bearer(client, "/api/v1/rest/stats", token).status_code == 200
    assert _bearer(client, "/api/v1/rest/stats", token).status_code == 200
    limited = _bearer(client, "/api/v1/rest/stats", token)
    assert limited.status_code == 429
    assert limited["Retry-After"]
    assert limited.json()["code"] == "rate_limited"
