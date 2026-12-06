import json
from pathlib import Path

import pytest
from django.test import Client

from apps.codes.lab import assess
from apps.codes.matrix import encode_matrix

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = json.loads((ROOT / "shared" / "qr-lab-fixtures.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", FIXTURES["cases"], ids=lambda item: item["name"])
def test_lab_fixtures_are_reproducible(case):
    matrix = encode_matrix(case["text"], case["ecc"], logo=case["logo"])
    report = assess(matrix, case["style"], case["print"] or None)
    assert report == case["report"]


def test_bad_codes_warn_and_block_print():
    text = "https://example.com"
    weak = assess(
        encode_matrix(text),
        {"foreground": "#999999", "background": "#ffffff", "logoScale": 0},
    )
    assert "contrast" in weak["reasons"]
    assert weak["printAllowed"] is False
    assert weak["downloadAllowed"] is True
    huge = assess(
        encode_matrix(text, logo=True),
        {"foreground": "#000000", "background": "#ffffff", "logoScale": 0.6},
    )
    assert "logo" in huge["reasons"]
    assert huge["score"] < 90
    tiny = assess(
        encode_matrix(text),
        {"foreground": "#000000", "background": "#ffffff", "logoScale": 0},
        {"distanceMm": 300, "sideMm": 8},
    )
    assert "module" in tiny["reasons"]
    assert tiny["moduleMm"] < 0.4


@pytest.mark.django_db
def test_print_of_weak_contrast_is_refused():
    client = Client()
    refused = client.post(
        "/api/v1/render",
        data={
            "kind": "url",
            "fields": {"url": "example.com"},
            "format": "pdf",
            "style": {"foreground": "#999999", "background": "#ffffff"},
        },
        content_type="application/json",
    )
    assert refused.status_code == 422
    assert refused.json()["fields"]["request"] == "print"
    assert "999999" not in refused.content.decode()
    allowed = client.post(
        "/api/v1/render",
        data={
            "kind": "url",
            "fields": {"url": "example.com"},
            "format": "png",
            "style": {"foreground": "#999999", "background": "#ffffff"},
        },
        content_type="application/json",
    )
    assert allowed.status_code == 200
