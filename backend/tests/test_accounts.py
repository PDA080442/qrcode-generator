"""Accounts, roles, limits, uploads, and the closed public signup."""

import io
import json

import pytest
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, override_settings
from django.utils import timezone
from PIL import Image

from apps.accounts.models import Consent, User
from apps.codes.models import Asset, QrCode
from infrastructure.ratelimit import reset_counters

PASSWORD = "Phase5-cabinet"
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"


def csrf_client():
    client = Client()
    assert client.get("/api/v1/auth/session").status_code == 200
    token = client.cookies["csrftoken"].value
    return client, token


def post(client, path, body, token, **extra):
    return client.post(
        path,
        data=json.dumps(body),
        content_type="application/json",
        HTTP_X_CSRFTOKEN=token,
        **extra,
    )


def active_user(email="owner@example.com"):
    return User.objects.create_user(
        email,
        PASSWORD,
        status="active",
        is_active=True,
        email_verified_at=timezone.now(),
    )


def sign_in(email="owner@example.com"):
    client, token = csrf_client()
    response = post(client, "/api/v1/auth/login", {"email": email, "password": PASSWORD}, token)
    assert response.status_code == 200, response.content
    return client, client.cookies["csrftoken"].value


@pytest.mark.django_db
def test_public_signup_is_closed_by_default():
    from django.conf import settings

    assert settings.PUBLIC_SIGNUP is False
    response = Client().post(
        "/api/v1/auth/register",
        data=json.dumps({"email": "new@example.com", "password": PASSWORD}),
        content_type="application/json",
    )
    assert response.status_code == 403
    body = response.json()
    assert body["code"] == "signup_closed"
    assert PASSWORD not in response.content.decode()
    assert User.objects.filter(email="new@example.com").count() == 0


@pytest.mark.django_db
@override_settings(PUBLIC_SIGNUP=True, EMAIL_BACKEND=EMAIL_BACKEND, MAIL_PROVIDER="locmem")
def test_signup_flow_when_the_flag_is_on():
    client, token = csrf_client()
    created = post(
        client,
        "/api/v1/auth/register",
        {
            "email": "new@example.com",
            "password": PASSWORD,
            "consents": {"registration": True, "analytics": False, "mailing": False},
        },
        token,
    )
    assert created.status_code == 200
    user = User.objects.get(email="new@example.com")
    assert user.status == "pending"
    assert user.password.startswith("argon2")
    assert len(mail.outbox) == 1
    raw = mail.outbox[0].body.split(": ", 1)[1].split()[0]
    confirmed = post(client, "/api/v1/auth/confirm", {"token": raw}, token)
    assert confirmed.status_code == 200
    user.refresh_from_db()
    assert user.status == "active"
    logged = post(
        client,
        "/api/v1/auth/login",
        {"email": "new@example.com", "password": PASSWORD},
        token,
    )
    assert logged.status_code == 200
    assert logged.json()["authenticated"] is True


@pytest.mark.django_db
@override_settings(EMAIL_BACKEND=EMAIL_BACKEND, MAIL_PROVIDER="locmem")
def test_invite_works_while_signup_stays_closed():
    staff = active_user("staff@example.com")
    staff.is_staff = True
    staff.save(update_fields=["is_staff"])
    client, token = sign_in("staff@example.com")
    invited = post(client, "/api/v1/auth/invites", {"email": "guest@example.com"}, token)
    assert invited.status_code == 200
    raw = mail.outbox[0].body.split(": ", 1)[1].split()[0]
    outsider, outsider_token = csrf_client()
    accepted = post(
        outsider,
        "/api/v1/auth/invites/accept",
        {"token": raw, "password": PASSWORD},
        outsider_token,
    )
    assert accepted.status_code == 200
    guest, _guest_token = sign_in("guest@example.com")
    assert guest.get("/api/v1/auth/session").json()["email"] == "guest@example.com"
    closed = outsider.post(
        "/api/v1/auth/register",
        data=json.dumps({"email": "other@example.com", "password": PASSWORD}),
        content_type="application/json",
    )
    assert closed.status_code == 403


@pytest.mark.django_db
@override_settings(AUTH_ATTEMPT_LIMIT=2, AUTH_ATTEMPT_WINDOW=900)
def test_login_attempt_limit_and_logout():
    active_user()
    client, token = csrf_client()
    for _ in range(2):
        failed = post(
            client,
            "/api/v1/auth/login",
            {"email": "owner@example.com", "password": "wrong-password-1"},
            token,
        )
        assert failed.status_code == 401
    blocked = post(
        client,
        "/api/v1/auth/login",
        {"email": "owner@example.com", "password": PASSWORD},
        token,
    )
    assert blocked.status_code == 429
    assert int(blocked["Retry-After"]) >= 1


@pytest.mark.django_db
def test_logout_ends_the_session():
    active_user()
    client, token = sign_in()
    assert post(client, "/api/v1/auth/logout", {}, token).status_code == 200
    assert client.get("/api/v1/auth/session").json()["authenticated"] is False
    client, token = sign_in()
    bare = client.generic("POST", "/api/v1/auth/logout", HTTP_X_CSRFTOKEN=token)
    assert bare.status_code == 200, bare.content
    assert client.get("/api/v1/auth/session").json()["authenticated"] is False


@pytest.mark.django_db
def test_revoke_drops_the_other_session():
    active_user()
    first, first_token = sign_in()
    second, _second_token = sign_in()
    assert post(first, "/api/v1/auth/revoke", {}, first_token).status_code == 200
    assert second.get("/api/v1/auth/session").json()["authenticated"] is False


@pytest.mark.django_db
@override_settings(EMAIL_BACKEND=EMAIL_BACKEND, MAIL_PROVIDER="locmem")
def test_password_reset_is_single_use():
    active_user()
    client, token = csrf_client()
    missing = post(
        client,
        "/api/v1/auth/password-reset",
        {"email": "missing@example.com"},
        token,
    )
    assert missing.status_code == 200
    assert mail.outbox == []
    sent = post(
        client,
        "/api/v1/auth/password-reset",
        {"email": "owner@example.com"},
        token,
    )
    assert sent.status_code == 200
    raw = mail.outbox[0].body.split(": ", 1)[1].split()[0]
    new_password = "Phase5-reset-ok"
    done = post(
        client,
        "/api/v1/auth/password-reset/confirm",
        {"token": raw, "password": new_password},
        token,
    )
    assert done.status_code == 200
    again = post(
        client,
        "/api/v1/auth/password-reset/confirm",
        {"token": raw, "password": new_password},
        token,
    )
    assert again.status_code == 422
    logged = post(
        client,
        "/api/v1/auth/login",
        {"email": "owner@example.com", "password": new_password},
        token,
    )
    assert logged.status_code == 200


@pytest.mark.django_db
def test_roles_stop_a_viewer_from_changing_or_deleting():
    owner = active_user()
    viewer = active_user("viewer@example.com")
    client, token = sign_in()
    created = post(
        client,
        "/api/v1/codes",
        {
            "title": "Карточка",
            "kind": "url",
            "payload": "https://example.com/a",
            "style": {"foreground": "#000000"},
        },
        token,
    )
    assert created.status_code == 200
    code_id = created.json()["id"]
    granted = post(
        client,
        f"/api/v1/codes/{code_id}/grants",
        {"email": viewer.email, "role": "viewer"},
        token,
    )
    assert granted.status_code == 200
    other, other_token = sign_in("viewer@example.com")
    assert other.get(f"/api/v1/codes/{code_id}").status_code == 200
    edited = post(
        other,
        f"/api/v1/codes/{code_id}",
        {"style": {"foreground": "#111111"}},
        other_token,
    )
    # POST is not the edit route; the viewer uses PATCH.
    assert edited.status_code in {404, 405}
    patched = other.patch(
        f"/api/v1/codes/{code_id}",
        data=json.dumps({"style": {"foreground": "#111111"}, "payload": "https://example.com/b"}),
        content_type="application/json",
        HTTP_X_CSRFTOKEN=other_token,
    )
    assert patched.status_code == 403
    assert other.delete(f"/api/v1/codes/{code_id}", HTTP_X_CSRFTOKEN=other_token).status_code == 403
    owner_patch = client.patch(
        f"/api/v1/codes/{code_id}",
        data=json.dumps({"style": {"foreground": "#222222"}, "payload": "https://example.com/b"}),
        content_type="application/json",
        HTTP_X_CSRFTOKEN=token,
    )
    assert owner_patch.status_code == 200
    assert owner_patch.json()["payload"] == "https://example.com/a"
    assert owner_patch.json()["style"]["foreground"] == "#222222"
    assert QrCode.objects.get(pk=code_id).owner_id == owner.id


@pytest.mark.django_db
def test_cabinet_search_clone_folder_and_private_refusal():
    active_user()
    client, token = sign_in()
    folder = post(client, "/api/v1/folders", {"name": "Визитки"}, token)
    assert folder.status_code == 200
    saved = post(
        client,
        "/api/v1/codes",
        {
            "title": "Сайт",
            "kind": "url",
            "payload": "https://example.com/find-me",
            "folder": folder.json()["id"],
        },
        token,
    )
    assert saved.status_code == 200
    refused = post(
        client,
        "/api/v1/codes",
        {"title": "Сеть", "kind": "wifi", "payload": "WIFI:T:WPA;S:Cafe;P:secret;;"},
        token,
    )
    assert refused.status_code == 422
    assert QrCode.objects.filter(kind="wifi").count() == 0
    found = client.get("/api/v1/codes", {"q": "find-me", "folder": folder.json()["id"]})
    assert found.status_code == 200
    assert len(found.json()) == 1
    cloned = post(client, f"/api/v1/codes/{saved.json()['id']}/clone", {}, token)
    assert cloned.status_code == 200
    assert cloned.json()["payload"] == "https://example.com/find-me"
    assert QrCode.objects.count() == 2
    removed = post(
        client,
        "/api/v1/cabinet/bulk",
        {"ids": [saved.json()["id"], cloned.json()["id"]], "action": "delete"},
        token,
    )
    assert removed.status_code == 200
    assert QrCode.objects.count() == 0


@pytest.mark.django_db
def test_upload_reencodes_and_rejects_a_fake_image():
    active_user()
    client, token = sign_in()
    buffer = io.BytesIO()
    Image.new("RGB", (2, 2), "red").save(buffer, format="PNG")
    uploaded = client.post(
        "/api/v1/assets",
        data={"file": SimpleUploadedFile("logo.png", buffer.getvalue(), content_type="image/png")},
        HTTP_X_CSRFTOKEN=token,
    )
    assert uploaded.status_code == 200, uploaded.content
    body = uploaded.json()
    assert body["status"] == "clean"
    asset = Asset.objects.get(pk=body["id"])
    assert "logo" not in asset.storage_key
    fetched = client.get(f"/api/v1/assets/{body['id']}")
    assert fetched.status_code == 200
    assert fetched["X-Content-Type-Options"] == "nosniff"
    assert fetched["Content-Type"].startswith("image/png")
    assert fetched.content.startswith(b"\x89PNG")
    fake = client.post(
        "/api/v1/assets",
        data={"file": SimpleUploadedFile("note.png", b"not-an-image", content_type="image/png")},
        HTTP_X_CSRFTOKEN=token,
    )
    assert fake.status_code == 422
    assert Asset.objects.count() == 1


@pytest.mark.django_db
@override_settings(
    RATELIMIT_RULES=(
        '{"login":{"path_prefix":"/api/v1/auth/login","limit":2,"window_seconds":60},'
        '"reset":{"path_prefix":"/api/v1/auth/password-reset","limit":1,"window_seconds":60},'
        '"upload":{"path_prefix":"/api/v1/assets","limit":1,"window_seconds":60},'
        '"links":{"path_prefix":"/api/v1/codes","limit":1,"window_seconds":60}}'
    )
)
def test_configured_limits_cover_login_reset_upload_and_codes():
    reset_counters()
    client, token = csrf_client()
    body = {"email": "owner@example.com", "password": "wrong-password-1"}
    assert post(client, "/api/v1/auth/login", body, token).status_code == 401
    assert post(client, "/api/v1/auth/login", body, token).status_code == 401
    blocked = post(client, "/api/v1/auth/login", body, token)
    assert blocked.status_code == 429
    reset_counters()
    first_reset = post(client, "/api/v1/auth/password-reset", {"email": "a@example.com"}, token)
    second_reset = post(client, "/api/v1/auth/password-reset", {"email": "a@example.com"}, token)
    assert first_reset.status_code == 200
    assert second_reset.status_code == 429
    reset_counters()
    assert client.post("/api/v1/assets", HTTP_X_CSRFTOKEN=token).status_code != 429
    assert client.post("/api/v1/assets", HTTP_X_CSRFTOKEN=token).status_code == 429
    reset_counters()
    first = post(
        client,
        "/api/v1/codes",
        {"title": "A", "kind": "url", "payload": "https://a.example"},
        token,
    )
    second = post(
        client,
        "/api/v1/codes",
        {"title": "B", "kind": "url", "payload": "https://b.example"},
        token,
    )
    assert first.status_code != 429
    assert second.status_code == 429


@pytest.mark.django_db
def test_account_deletion_removes_codes_and_files():
    active_user()
    client, token = sign_in()
    post(
        client,
        "/api/v1/codes",
        {"title": "Сайт", "kind": "url", "payload": "https://example.com"},
        token,
    )
    preview = client.get("/api/v1/account/deletion")
    assert preview.status_code == 200
    assert preview.json()["dynamic"] == "retire"
    assert "codes" in preview.json()["removes"]
    missing = post(
        client,
        "/api/v1/account/deletion",
        {"password": PASSWORD, "acknowledge": False},
        token,
    )
    assert missing.status_code == 422
    done = post(
        client,
        "/api/v1/account/deletion",
        {"password": PASSWORD, "acknowledge": True},
        token,
    )
    assert done.status_code == 200
    assert QrCode.objects.count() == 0
    user = User.objects.get(status="deleted")
    assert user.deleted_at is not None
    assert user.email.startswith("deleted-")
    again, again_token = csrf_client()
    refused = post(
        again,
        "/api/v1/auth/login",
        {"email": "owner@example.com", "password": PASSWORD},
        again_token,
    )
    assert refused.status_code == 401


@pytest.mark.django_db
def test_admin_is_not_on_the_default_path():
    assert Client().get("/admin/").status_code == 404
    page = Client().get("/staff-console/login/")
    assert page.status_code == 200


@pytest.mark.django_db
@override_settings(DJANGO_ENV="production", ADMIN_ALLOWED_IPS=[])
def test_production_admin_requires_an_allow_list():
    assert Client().get("/staff-console/login/").status_code == 403


@pytest.mark.django_db
def test_consent_kinds_are_stored_separately():
    user = active_user()
    for kind, granted in (("registration", True), ("analytics", False), ("marketing", False)):
        Consent.objects.create(user=user, kind=kind, granted=granted, source="schema")
    assert set(Consent.objects.values_list("kind", flat=True)) == {
        "registration",
        "analytics",
        "marketing",
    }


@pytest.mark.django_db
def test_session_mode_defaults_to_cookie_and_jwt_can_rotate():
    from django.conf import settings

    assert settings.SESSION_MODE == "cookie"
    client, token = csrf_client()
    assert post(client, "/api/v1/auth/refresh", {"refresh": "nope"}, token).status_code == 404


@pytest.mark.django_db
@override_settings(SESSION_MODE="jwt")
def test_jwt_refresh_rotates_and_logout_revokes():
    active_user()
    client = Client()
    logged = client.post(
        "/api/v1/auth/login",
        data=json.dumps({"email": "owner@example.com", "password": PASSWORD}),
        content_type="application/json",
    )
    assert logged.status_code == 200, logged.content
    refresh = logged.json()["refresh"]
    access = logged.json()["access"]
    rotated = client.post(
        "/api/v1/auth/refresh",
        data=json.dumps({"refresh": refresh}),
        content_type="application/json",
    )
    assert rotated.status_code == 200
    stale = client.post(
        "/api/v1/auth/refresh",
        data=json.dumps({"refresh": refresh}),
        content_type="application/json",
    )
    assert stale.status_code == 401
    current = rotated.json()["refresh"]
    gone = client.post(
        "/api/v1/auth/logout",
        data=json.dumps({"refresh": current}),
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Bearer {access}",
    )
    assert gone.status_code == 200
    denied = client.post(
        "/api/v1/auth/refresh",
        data=json.dumps({"refresh": current}),
        content_type="application/json",
    )
    assert denied.status_code == 401
