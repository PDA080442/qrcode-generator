import logging

import pytest
from django.test import Client, override_settings

from apps.codes.barcode import (
    _CODE128,
    code39_check,
    code128_check,
    ean13_check,
    encode_barcode,
    symbologies,
)
from apps.codes.gost import account_key_ok, build_gost, inn_ok, validate_gost
from apps.codes.models import Lead, ReviewNote
from apps.codes.payloads import build_payload
from apps.codes.privacy import cloud_allowed
from apps.codes.render import render_request
from apps.codes.rf import accept_lead, accept_review, route_review, wallet_pass, wallet_status
from apps.codes.sbp import sbp_from_requisites
from infrastructure.logging import redact_text

BIK = "044525225"
ACCOUNT = "40702810900000000000"
CORR = "30101810100000000000"
HOST_PATH = "AS1000670LSS7DN18SJQDNP4B05KLJL2"

VALID = {
    "name": "ООО Ромашка",
    "personalAcc": ACCOUNT,
    "bankName": "Банк Чертёж",
    "bic": BIK,
    "correspAcc": CORR,
    "sum": "15000",
    "purpose": "Оплата заказа",
    "payeeInn": "7707083893",
    "kpp": "773601001",
    "cbc": "18210102010011000110",
    "oktmo": "45382000",
}


def test_gost_string_and_rejections():
    text = build_gost(VALID)
    assert text.startswith("ST00012|")
    assert f"PersonalAcc={ACCOUNT}" in text
    assert "Sum=15000" in text
    assert text.index("Name=") < text.index("PersonalAcc=") < text.index("Sum=")
    assert validate_gost(VALID)["critical"] == []
    assert account_key_ok(BIK, ACCOUNT)
    assert account_key_ok("044525000", "40102810300000000000")
    assert inn_ok("7707083893")
    assert inn_ok("500100732259")
    bad = {**VALID, "personalAcc": "40702810000000000000"}
    assert any(item["code"] == "key" for item in validate_gost(bad)["critical"])
    with pytest.raises(ValueError):
        build_gost(bad)
    with pytest.raises(ValueError):
        build_gost({**VALID, "purpose": "Оплата|счёта"})
    with pytest.raises(ValueError):
        build_gost({**VALID, "sum": "150.00"})
    with pytest.raises(ValueError):
        build_gost({**VALID, "payeeInn": "7707083894"})
    with pytest.raises(ValueError):
        build_gost({**VALID, "kpp": "77360100"})
    with pytest.raises(ValueError):
        build_gost({**VALID, "cbc": "1821010201001100011"})
    with pytest.raises(ValueError):
        build_gost({**VALID, "oktmo": "4538200"})
    zero = validate_gost({**VALID, "sum": "0"})
    assert zero["critical"] == []
    assert any(item["code"] == "sum-zero" for item in zero["warnings"])
    assert "ООО Ромашка" not in redact_text(text)
    assert ACCOUNT not in redact_text(f"PersonalAcc={ACCOUNT}")
    assert not cloud_allowed("gost", text)
    assert not cloud_allowed("url", text)


def test_sbp_accepts_only_a_pasted_bank_link():
    from apps.codes.provisional import load_provisional

    host = load_provisional()["paymentHost"]
    link = f"https://{host}/{HOST_PATH}"
    assert build_payload("payment", {"url": link}) == link
    with pytest.raises(ValueError, match="sbp-requisites"):
        sbp_from_requisites({"personalAcc": ACCOUNT, "bic": BIK, "name": "ООО Ромашка"})
    with pytest.raises(ValueError, match="sbp-requisites"):
        build_payload("payment", {"url": link, "personalAcc": ACCOUNT, "bic": BIK})
    with pytest.raises(ValueError):
        build_payload("payment", {"url": f"https://{host}/"})
    with pytest.raises(ValueError):
        build_payload("payment", {"url": ACCOUNT})
    with pytest.raises(ValueError, match="sbp-requisites"):
        sbp_from_requisites(VALID)


def test_presets_are_url_templates():
    assert build_payload("social", {"preset": "telegram", "value": "cafe"}) == "https://t.me/cafe"
    assert build_payload("social", {"preset": "whatsapp", "value": "+7 999 123-45-67"}) == (
        "https://wa.me/79991234567"
    )
    assert (
        build_payload("social", {"preset": "cz", "value": "https://example.com/check/1"})
        == "https://example.com/check/1"
    )
    with pytest.raises(ValueError):
        build_payload("social", {"preset": "cz", "value": "010460000000000021"})


def test_barcode_checksums_and_set():
    assert symbologies() == ["ean13", "ean8", "upca", "code128", "code39", "itf"]
    assert len(_CODE128) == 107
    assert _CODE128[104] == "211214"
    assert _CODE128[106] == "2331112"
    assert ean13_check("590123412345") == "7"
    ean = encode_barcode("ean13", "590123412345")
    assert ean["text"] == "5901234123457"
    assert ean["check"] == "7"
    assert "<rect" in ean["svg"]
    with pytest.raises(ValueError):
        encode_barcode("ean13", "5901234123458")
    assert encode_barcode("upca", "03600029145")["text"] == "036000291452"
    assert code39_check("ABC") == "X"
    assert encode_barcode("code39", "ABC")["text"] == "ABCX"
    assert code128_check([40, 41]) == 20
    assert encode_barcode("code128", "HI")["check"] == "20"
    itf = encode_barcode("itf", "12")
    assert itf["check"].isdigit()
    assert len(itf["text"]) % 2 == 0


@pytest.mark.django_db
def test_review_route_and_flags_block_storage():
    assert route_review(5) == "positive"
    assert route_review(3) == "private"
    assert accept_review(5, "тайна", ["https://example.com/maps"])["status"] == "held"
    assert accept_lead("Иван", "ivan@example.com", "хочу связь")["status"] == "disabled"
    assert Lead.objects.count() == 0
    assert ReviewNote.objects.count() == 0
    with pytest.raises(ValueError, match="unsigned"):
        wallet_pass({"name": "Иван"})
    assert wallet_status()["signed"] is False
    assert wallet_status()["status"] == "unsigned"


@pytest.mark.django_db
def test_enabled_lead_stores_without_logging_the_name(caplog):
    with override_settings(LEADS_ENABLED=True):
        with caplog.at_level(logging.INFO, logger="qr.rf"):
            result = accept_lead("Скрытый", "hidden@example.com", "заметка")
    assert result["status"] == "stored"
    assert Lead.objects.count() == 1
    assert "Скрытый" not in caplog.text
    assert "hidden@example.com" not in caplog.text


@pytest.mark.django_db
def test_render_refuses_gost_requisites(caplog):
    with caplog.at_level(logging.DEBUG):
        with pytest.raises(ValueError, match="private"):
            render_request({"kind": "gost", "fields": VALID, "format": "svg"})
        response = Client().post(
            "/api/v1/render",
            data={"kind": "gost", "fields": VALID, "format": "svg"},
            content_type="application/json",
        )
    assert response.status_code == 422
    body = response.content.decode()
    assert ACCOUNT not in body
    assert "Ромашка" not in body
    assert ACCOUNT not in caplog.text
    assert "Ромашка" not in caplog.text
