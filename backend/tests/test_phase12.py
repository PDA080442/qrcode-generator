"""Legal surface: rights, consents, and flags that stay off."""

import json
from pathlib import Path

import pytest
from django.test import Client, override_settings

from apps.accounts.legal import vendor_scripts
from apps.accounts.models import Consent, SubjectRequest, User
from tests.test_accounts import PASSWORD, active_user, csrf_client, post

ROOT = Path(__file__).resolve().parents[2]
COPY_ROOTS = (
    ROOT / "frontend" / "src" / "i18n",
    ROOT / "backend" / "infrastructure" / "messages.py",
    ROOT / "backend" / "templates" / "help.html",
)
BANNED = (
    "soc2",
    "soc 2",
    "official partner",
    "официальный партн",
    "мы выдаём qr",
    "we issue a qr",
)


def test_production_defaults_keep_the_gates_closed():
    from django.conf import settings

    assert settings.PUBLIC_SIGNUP is False
    assert settings.ANALYTICS_COLLECTION is False
    assert settings.LEADS_ENABLED is False
    assert settings.REVIEWS_PUBLISHED is False
    assert settings.PAYMENTS_ENABLED is False
    assert settings.SITE_COUNTERS is False
    assert settings.DATA_REGION == ""
    assert settings.GA_MEASUREMENT_ID == ""
    assert settings.METRIKA_COUNTER_ID == ""
    assert settings.META_PIXEL_ID == ""
    assert settings.GOOGLE_ADS_ID == ""
    assert vendor_scripts() == []


def test_copy_does_not_overclaim_official_services():
    offenders = []
    for root in COPY_ROOTS:
        paths = [root] if root.is_file() else root.rglob("*.ts")
        for path in paths:
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8").lower()
            for snippet in BANNED:
                if snippet in text:
                    offenders.append(f"{path}:{snippet}")
    assert offenders == []
    honest = (ROOT / "frontend" / "src" / "i18n" / "dictionaries" / "ru.ts").read_text(
        encoding="utf-8"
    )
    assert "не выдаёт QR_ID" in honest
    assert "не сервис маркировки" in honest


@pytest.mark.django_db
def test_privacy_offer_and_rights_are_drafts_without_vendor_scripts():
    client = Client()
    privacy = client.get("/legal/privacy/")
    text = privacy.content.decode()
    assert privacy.status_code == 200
    assert "не является юридическим документом" in text
    assert "Юрист его ещё не подписывал" in text
    assert "mc.yandex" not in text
    assert "googletagmanager" not in text
    assert "facebook.net" not in text
    offer = client.get("/legal/offer/").content.decode()
    assert "Приём платежей выключен" in offer
    assert "Реквизиты приёма оплаты не заданы" in offer
    rights = client.get("/legal/rights/")
    assert rights.status_code == 200
    assert "/legal/rights/" in client.get("/sitemap.xml").content.decode()
    landing = client.get("/").content.decode()
    assert "cookie-banner" in landing
    assert "Только необходимые" in landing


@pytest.mark.django_db
@override_settings(
    SITE_COUNTERS=True,
    METRIKA_COUNTER_ID="1",
    GA_MEASUREMENT_ID="G-1",
    META_PIXEL_ID="1",
    GOOGLE_ADS_ID="1",
)
def test_counter_flags_still_emit_no_vendor_script():
    page = Client().get("/").content.decode()
    for host in ("mc.yandex", "googletagmanager", "google-analytics", "facebook.net"):
        assert host not in page
    assert vendor_scripts() == []


@pytest.mark.django_db
def test_cookie_choice_is_journaled_and_collection_stays_off():
    from django.conf import settings

    client = Client()
    saved = client.post("/legal/cookies/", {"choice": "counters"}, follow=True)
    assert saved.status_code == 200
    assert "cookie-banner" not in saved.content.decode()
    row = Consent.objects.get(kind="cookies")
    assert row.user_id is None
    assert row.granted is True
    assert settings.ANALYTICS_COLLECTION is False
    assert settings.SITE_COUNTERS is False


@pytest.mark.django_db
def test_subject_can_read_correct_export_and_appeal_without_payloads():
    user = active_user()
    from apps.codes.models import QrCode

    QrCode.objects.create(
        owner=user,
        title="Лист",
        kind="url",
        payload="https://example.com/secret-path",
    )
    client, token = csrf_client()
    logged = post(
        client,
        "/api/v1/auth/login",
        {"email": "owner@example.com", "password": PASSWORD},
        token,
    )
    assert logged.status_code == 200
    token = client.cookies["csrftoken"].value
    denied = Client().get("/api/v1/me")
    assert denied.status_code == 401
    snapshot = client.get("/api/v1/me")
    body = snapshot.json()
    assert body["email"] == "owner@example.com"
    assert body["flags"]["analyticsCollection"] is False
    assert body["flags"]["paymentsEnabled"] is False
    assert "secret-path" not in snapshot.content.decode()
    renamed = client.patch(
        "/api/v1/me",
        data=json.dumps({"displayName": "Анна Чертёж"}),
        content_type="application/json",
        HTTP_X_CSRFTOKEN=token,
    )
    assert renamed.status_code == 200
    assert renamed.json()["displayName"] == "Анна Чертёж"
    chosen = post(
        client,
        "/api/v1/me/consents",
        {"kind": "analytics", "granted": True},
        token,
    )
    assert chosen.status_code == 200
    assert chosen.json()["consents"]["analytics"] is True
    assert chosen.json()["flags"]["analyticsCollection"] is False
    appeal = post(
        client,
        "/api/v1/me/appeals",
        {"kind": "correction", "note": "Прошу сменить почту вручную"},
        token,
    )
    assert appeal.status_code == 200
    request_row = SubjectRequest.objects.get(kind="correction")
    assert request_row.status == "open"
    assert request_row.user_id == user.id
    exported = client.get("/api/v1/me/export")
    assert exported.status_code == 200
    assert "attachment" in exported["Content-Disposition"]
    assert "secret-path" not in exported.content.decode()
    assert exported.json()["history"][0]["kind"] == "analytics"


@pytest.mark.django_db
@override_settings(PUBLIC_SIGNUP=True)
def test_open_registration_requires_a_separate_consent_and_the_default_stays_closed():
    client, token = csrf_client()
    refused = post(
        client,
        "/api/v1/auth/register",
        {"email": "new@example.com", "password": PASSWORD},
        token,
    )
    assert refused.status_code == 422
    assert refused.json()["code"] == "consent_required"
    assert User.objects.filter(email="new@example.com").count() == 0
    created = post(
        client,
        "/api/v1/auth/register",
        {
            "email": "new@example.com",
            "password": PASSWORD,
            "consents": {"registration": True, "analytics": False, "mailing": True},
        },
        token,
    )
    assert created.status_code == 200
    user = User.objects.get(email="new@example.com")
    kinds = set(Consent.objects.filter(user=user).values_list("kind", "granted"))
    assert ("registration", True) in kinds
    assert ("mailing", True) in kinds
    assert ("analytics", False) in kinds


@pytest.mark.django_db
def test_deletion_keeps_the_consent_journal_without_the_person():
    user = active_user()
    Consent.objects.create(user=user, kind="registration", granted=True, source="register")
    client, token = csrf_client()
    post(
        client,
        "/api/v1/auth/login",
        {"email": "owner@example.com", "password": PASSWORD},
        token,
    )
    token = client.cookies["csrftoken"].value
    removed = post(
        client,
        "/api/v1/account/deletion",
        {"password": PASSWORD, "acknowledge": True},
        token,
    )
    assert removed.status_code == 200
    row = Consent.objects.get(kind="registration")
    assert row.user_id is None
    assert row.granted is True
