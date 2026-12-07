"""On-prem package: local adapters, no operator domain, license still open."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest
from django.conf import settings
from django.test import Client

from apps.accounts.legal import go_live_flags, vendor_scripts
from apps.codes.matrix import encode_matrix
from apps.codes.provisional import load_provisional

ROOT = Path(__file__).resolve().parents[2]
URL = re.compile(r"https?://([^/\s\"']+)")
ALLOWED_URL_HOSTS = {"127.0.0.1", "localhost"}
VENDOR_HOSTS = (
    "amazonaws.com",
    "googleapis.com",
    "stripe.com",
    "sentry.io",
    "facebook.net",
    "facebook.com",
    "doubleclick.net",
    "gstatic.com",
    "mc.yandex",
    "google-analytics.com",
)
SCAN_SUFFIXES = {".yml", ".yaml", ".sh", ".example", ".conf", ".template"}


def test_onprem_package_check_script():
    subprocess.check_call(["sh", str(ROOT / "deploy" / "check-onprem.sh")])


def test_self_host_tree_has_no_operator_domain():
    offenders = []
    for path in (ROOT / "deploy").rglob("*"):
        if not path.is_file():
            continue
        if path.suffix not in SCAN_SUFFIXES and path.name != ".env.example":
            continue
        text = path.read_text(encoding="utf-8").lower()
        for host in URL.findall(text):
            name = host.split(":", 1)[0]
            if "$" in host or name in ALLOWED_URL_HOSTS:
                continue
            offenders.append(f"{path.relative_to(ROOT)}:{host}")
        for vendor in VENDOR_HOSTS:
            if vendor in text:
                offenders.append(f"{path.relative_to(ROOT)}:{vendor}")
    assert offenders == []


def test_license_choice_stays_empty():
    text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "OD-25" in text
    assert "ничего не разрешает" in text
    assert load_provisional()["licenseId"] == ""


@pytest.mark.django_db
def test_default_instance_does_not_need_outbound_services():
    encoded = encode_matrix("offline-check")
    assert encoded["modules"]
    response = Client().get("/healthz")
    assert response.status_code == 200
    body = response.json()
    assert body["checks"]["database"] == "ok"
    assert vendor_scripts() == []
    flags = go_live_flags()
    assert flags == {
        "publicSignup": False,
        "analyticsCollection": False,
        "leadsEnabled": False,
        "reviewsPublished": False,
        "paymentsEnabled": False,
        "siteCounters": False,
        "dataRegion": "",
    }
    assert settings.MAIL_PROVIDER == "console"
    assert settings.STORAGE_BACKEND == "local"
    assert settings.QUEUE_BACKEND == "inline"
    assert settings.WEBHOOK_TRANSPORT == "memory"
    assert settings.GEO_SOURCE == "none"
    assert settings.S3_ENDPOINT_URL == ""
    assert settings.WALLET_APPLE_CERT.strip() == ""
    assert settings.WALLET_GOOGLE_ISSUER.strip() == ""
    assert settings.GA_MEASUREMENT_ID == ""
    assert settings.METRIKA_COUNTER_ID == ""
    assert settings.META_PIXEL_ID == ""
    assert settings.GOOGLE_ADS_ID == ""
    assert settings.PAYMENT_RECIPIENT == ""
    assert settings.PAYMENT_INN == ""
