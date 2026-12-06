"""Organizations, the role matrix, 2FA, and the test SSO adapter."""

import io
import json

import pytest
from django.core import mail
from django.test import Client, override_settings
from PIL import Image

from apps.accounts.models import User
from apps.accounts.totp import code_at
from apps.orgs.audit import record, scrub
from apps.orgs.models import AuditLog, Organization
from apps.orgs.sso import signed_assertion
from tests.test_accounts import PASSWORD, active_user, post, sign_in

EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"


def _png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (8, 8), "white").save(buffer, "PNG")
    return buffer.getvalue()


def _token() -> str:
    body = mail.outbox[-1].body
    return body.split(": ", 1)[1].split()[0]


def _org(client, token):
    created = post(client, "/api/v1/orgs", {"name": "Cafe"}, token)
    assert created.status_code == 200, created.content
    return created.json()


def _accept(raw: str, email: str):
    client = Client()
    assert client.get("/api/v1/auth/session").status_code == 200
    csrf = client.cookies["csrftoken"].value
    taken = post(client, "/api/v1/orgs/invites/accept", {"token": raw, "password": PASSWORD}, csrf)
    assert taken.status_code == 200, taken.content
    assert User.objects.filter(email=email, status="active").exists()


@pytest.mark.django_db
@override_settings(EMAIL_BACKEND=EMAIL_BACKEND, MAIL_PROVIDER="locmem")
def test_team_scenario_roles_domains_and_audit():
    from django.conf import settings

    assert settings.PUBLIC_SIGNUP is False
    assert settings.ANALYTICS_COLLECTION is False
    assert settings.ORG_ROLES == "owner,admin,member,observer"
    active_user("owner@example.com")
    client, token = sign_in("owner@example.com")
    org = _org(client, token)
    org_id = org["id"]
    project = post(client, f"/api/v1/orgs/{org_id}/projects", {"name": "Menu"}, token)
    assert project.status_code == 200, project.content
    folder = post(
        client,
        f"/api/v1/orgs/{org_id}/folders",
        {"name": "Lunch", "project": project.json()["id"]},
        token,
    )
    assert folder.status_code == 200, folder.content
    folder_id = folder.json()["id"]
    for address, role in (
        ("admin@example.com", "admin"),
        ("member@example.com", "member"),
        ("observer@example.com", "observer"),
    ):
        sent = post(
            client, f"/api/v1/orgs/{org_id}/invites", {"email": address, "role": role}, token
        )
        assert sent.status_code == 200, sent.content
        _accept(_token(), address)
    closed = Client().post(
        "/api/v1/auth/register",
        data=json.dumps({"email": "stranger@example.com", "password": PASSWORD}),
        content_type="application/json",
    )
    assert closed.status_code == 403
    code = post(
        client,
        "/api/v1/codes",
        {
            "title": "Lunch",
            "kind": "url",
            "payload": "https://example.com/lunch",
            "folder": folder_id,
        },
        token,
    )
    assert code.status_code == 200, code.content
    code_id = code.json()["id"]
    active_user("outsider@example.com")
    outsider, outsider_token = sign_in("outsider@example.com")
    assert outsider.get(f"/api/v1/orgs/{org_id}").status_code == 404
    assert (
        post(
            outsider,
            f"/api/v1/orgs/{org_id}/invites",
            {"email": "a@example.com", "role": "member"},
            outsider_token,
        ).status_code
        == 404
    )
    observer, observer_token = sign_in("observer@example.com")
    assert observer.get(f"/api/v1/orgs/{org_id}").status_code == 200
    assert observer.get(f"/api/v1/codes/{code_id}").status_code == 200
    denied = post(
        observer,
        "/api/v1/codes",
        {"title": "Nope", "kind": "url", "payload": "https://example.com/no", "folder": folder_id},
        observer_token,
    )
    assert denied.status_code == 403
    assert (
        observer.delete(f"/api/v1/codes/{code_id}", HTTP_X_CSRFTOKEN=observer_token).status_code
        == 403
    )
    assert (
        post(
            observer, f"/api/v1/orgs/{org_id}/projects", {"name": "Secret"}, observer_token
        ).status_code
        == 403
    )
    member, member_token = sign_in("member@example.com")
    added = post(
        member,
        "/api/v1/codes",
        {
            "title": "Soup",
            "kind": "url",
            "payload": "https://example.com/soup",
            "folder": folder_id,
        },
        member_token,
    )
    assert added.status_code == 200, added.content
    assert (
        post(
            member,
            f"/api/v1/orgs/{org_id}/invites",
            {"email": "x@example.com", "role": "observer"},
            member_token,
        ).status_code
        == 403
    )
    assert (
        member.delete(f"/api/v1/codes/{code_id}", HTTP_X_CSRFTOKEN=member_token).status_code == 403
    )
    locked = post(
        member,
        f"/api/v1/orgs/{org_id}/templates",
        {"name": "Brand", "style": {"foreground": "#111111"}, "locked": True},
        member_token,
    )
    assert locked.status_code == 403
    admin, admin_token = sign_in("admin@example.com")
    brand = post(
        admin,
        f"/api/v1/orgs/{org_id}/templates",
        {"name": "Brand", "style": {"foreground": "#111111"}, "locked": True},
        admin_token,
    )
    assert brand.status_code == 200, brand.content
    restyle = member.patch(
        f"/api/v1/codes/{code_id}",
        data=json.dumps({"style": {"foreground": "#ffffff"}}),
        content_type="application/json",
        HTTP_X_CSRFTOKEN=member_token,
    )
    assert restyle.status_code == 403
    assert (
        admin.delete(
            f"/api/v1/codes/{added.json()['id']}", HTTP_X_CSRFTOKEN=admin_token
        ).status_code
        == 200
    )
    domain = post(
        admin,
        f"/api/v1/orgs/{org_id}/domains",
        {"hostname": "menu.example", "whiteLabel": True},
        admin_token,
    )
    assert domain.status_code == 200, domain.content
    assert (
        post(
            member,
            f"/api/v1/orgs/{org_id}/domains",
            {"hostname": "other.example", "whiteLabel": False},
            member_token,
        ).status_code
        == 403
    )
    other = _org(outsider, outsider_token)
    clash = post(
        outsider,
        f"/api/v1/orgs/{other['id']}/domains",
        {"hostname": "menu.example", "whiteLabel": False},
        outsider_token,
    )
    assert clash.status_code == 422
    plan = post(
        admin,
        f"/api/v1/orgs/{org_id}/branding",
        {"color": "#112233", "panelHost": "panel.example"},
        admin_token,
    )
    assert plan.status_code == 403
    assert plan.json()["code"] == "plan_required"
    Organization.objects.filter(pk=org_id).update(plan="team")
    with override_settings(WHITE_LABEL_PLANS="team"):
        saved = post(
            admin,
            f"/api/v1/orgs/{org_id}/branding",
            {"color": "#112233", "panelHost": "panel.example"},
            admin_token,
        )
        assert saved.status_code == 200, saved.content
        painted = Client().get("/api/v1/cabinet/panel?host=panel.example")
        assert painted.status_code == 200, painted.content
        assert painted.json()["enabled"] is True, painted.content
        assert painted.json()["color"] == "#112233"
    sso = post(admin, f"/api/v1/orgs/{org_id}/sso", {"kind": "test"}, admin_token)
    assert sso.status_code == 200, sso.content
    guest = Client()
    assert guest.get("/api/v1/auth/session").status_code == 200
    guest_token = guest.cookies["csrftoken"].value
    entered = post(
        guest,
        "/api/v1/auth/sso",
        {"organization": org_id, "assertion": signed_assertion(org_id, "sso-guest@example.com")},
        guest_token,
    )
    assert entered.status_code == 200, entered.content
    assert entered.json()["email"] == "sso-guest@example.com"
    assert User.objects.filter(email="sso-guest@example.com").exists()
    joined = Organization.objects.get(pk=org_id).memberships.get(email="sso-guest@example.com")
    assert joined.status == "active"
    assert joined.organization_id == org_id
    oidc = post(
        admin,
        f"/api/v1/orgs/{org_id}/sso",
        {"kind": "oidc", "issuer": "https://idp.example", "clientId": "cabinet"},
        admin_token,
    )
    assert oidc.status_code == 200
    refused = post(
        guest,
        "/api/v1/auth/sso",
        {"organization": org_id, "assertion": signed_assertion(org_id, "other@example.com")},
        guest.cookies["csrftoken"].value,
    )
    assert refused.status_code == 422
    assert User.objects.filter(email="other@example.com").count() == 0
    journal = observer.get(f"/api/v1/orgs/{org_id}/audit")
    assert journal.status_code == 200
    raw = journal.content.decode()
    assert "password" not in raw
    assert "https://example.com/lunch" not in raw
    assert "WIFI:" not in raw
    assert any(row["action"] == "sso.join" for row in journal.json())
    assert any(row["action"] == "domain.add" for row in journal.json())


@pytest.mark.django_db
def test_audit_drops_sensitive_values():
    active_user()
    org = Organization.objects.create(name="Notes")
    record(
        org,
        User.objects.get(email="owner@example.com"),
        "note",
        "code",
        "1",
        {"password": "secret", "payload": "BEGIN:VCARD", "role": "member", "note": "WIFI:T:WPA"},
    )
    row = AuditLog.objects.get()
    assert row.meta == {"role": "member"}
    assert scrub({"token": "abc", "folder": 4}) == {"folder": 4}


@pytest.mark.django_db
def test_totp_is_required_after_it_is_enabled_and_the_secret_is_sealed():
    active_user()
    client, token = sign_in()
    started = post(client, "/api/v1/auth/totp/start", {}, token)
    assert started.status_code == 200, started.content
    secret = started.json()["secret"]
    user = User.objects.get(email="owner@example.com")
    assert secret not in user.totp_secret
    assert user.totp_enabled is False
    confirmed = post(
        client,
        "/api/v1/auth/totp/confirm",
        {"code": code_at(secret, __import__("time").time())},
        token,
    )
    assert confirmed.status_code == 200, confirmed.content
    recovery = confirmed.json()["recovery"]
    assert len(recovery) == 8
    client.get("/api/v1/auth/logout")
    fresh = Client()
    assert fresh.get("/api/v1/auth/session").status_code == 200
    csrf = fresh.cookies["csrftoken"].value
    waiting = post(
        fresh, "/api/v1/auth/login", {"email": "owner@example.com", "password": PASSWORD}, csrf
    )
    assert waiting.status_code == 200
    assert waiting.json()["mfa"] is True
    assert fresh.get("/api/v1/auth/session").json()["authenticated"] is False
    bad = post(
        fresh,
        "/api/v1/auth/login/totp",
        {"ticket": waiting.json()["ticket"], "code": "000000"},
        csrf,
    )
    assert bad.status_code == 401
    good = post(
        fresh,
        "/api/v1/auth/login/totp",
        {"ticket": waiting.json()["ticket"], "code": code_at(secret, __import__("time").time())},
        csrf,
    )
    assert good.status_code == 200, good.content
    assert fresh.get("/api/v1/auth/session").json()["authenticated"] is True
    fresh.post(
        "/api/v1/auth/logout",
        data="{}",
        content_type="application/json",
        HTTP_X_CSRFTOKEN=fresh.cookies["csrftoken"].value,
    )
    again = Client()
    assert again.get("/api/v1/auth/session").status_code == 200
    csrf = again.cookies["csrftoken"].value
    waiting = post(
        again, "/api/v1/auth/login", {"email": "owner@example.com", "password": PASSWORD}, csrf
    )
    used = post(
        again,
        "/api/v1/auth/login/totp",
        {"ticket": waiting.json()["ticket"], "code": recovery[0]},
        csrf,
    )
    assert used.status_code == 200, used.content
    again.post(
        "/api/v1/auth/logout",
        data="{}",
        content_type="application/json",
        HTTP_X_CSRFTOKEN=again.cookies["csrftoken"].value,
    )
    third = Client()
    assert third.get("/api/v1/auth/session").status_code == 200
    csrf = third.cookies["csrftoken"].value
    waiting = post(
        third, "/api/v1/auth/login", {"email": "owner@example.com", "password": PASSWORD}, csrf
    )
    reused = post(
        third,
        "/api/v1/auth/login/totp",
        {"ticket": waiting.json()["ticket"], "code": recovery[0]},
        csrf,
    )
    assert reused.status_code == 401


@pytest.mark.django_db
def test_member_moves_a_code_between_projects():
    active_user()
    client, token = sign_in()
    org = _org(client, token)
    first = post(client, f"/api/v1/orgs/{org['id']}/projects", {"name": "One"}, token)
    second = post(client, f"/api/v1/orgs/{org['id']}/projects", {"name": "Two"}, token)
    source = post(
        client,
        f"/api/v1/orgs/{org['id']}/folders",
        {"name": "A", "project": first.json()["id"]},
        token,
    )
    target = post(
        client,
        f"/api/v1/orgs/{org['id']}/folders",
        {"name": "B", "project": second.json()["id"]},
        token,
    )
    code = post(
        client,
        "/api/v1/codes",
        {
            "title": "Card",
            "kind": "url",
            "payload": "https://example.com/card",
            "folder": source.json()["id"],
        },
        token,
    )
    assert code.status_code == 200, code.content
    moved = post(
        client,
        f"/api/v1/orgs/{org['id']}/codes/{code.json()['id']}/move",
        {"folder": target.json()["id"]},
        token,
    )
    assert moved.status_code == 200, moved.content
    from apps.codes.models import QrCode

    row = QrCode.objects.get(pk=code.json()["id"])
    assert row.folder_id == target.json()["id"]
    assert row.organization_id == org["id"]
    assert row.payload not in AuditLog.objects.get(action="code.move").meta.values()
