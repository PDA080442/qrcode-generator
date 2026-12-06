import io
import json
import re
import zipfile
from pathlib import Path

import pytest
from django.test import Client, override_settings
from PIL import Image, ImageDraw
from pyzbar.pyzbar import decode

from apps.codes.matrix import encode_matrix, matrix_fingerprint
from apps.codes.payloads import build_payload, normalize_url
from apps.codes.provisional import load_provisional
from apps.codes.render import render_matrix, render_request
from infrastructure.ratelimit import reset_counters

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = json.loads((ROOT / "shared" / "qr-fixtures.json").read_text(encoding="utf-8"))


def _decode(image: Image.Image) -> str:
    found = decode(image.convert("RGB"))
    assert found, "scanner returned nothing"
    return found[0].data.decode("utf-8")


def _raster_from_rects(blob: bytes, pattern: str) -> Image.Image:
    text = blob.decode("latin-1")
    rects = [tuple(map(float, item)) for item in re.findall(pattern, text)]
    assert len(rects) > 10
    width = int(max(item[0] + item[2] for item in rects))
    height = int(max(item[1] + item[3] for item in rects))
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    for x, y, w, h in rects[1:]:
        draw.rectangle((x, height - y - h, x + w - 1, height - y - 1), fill="black")
    return image


@pytest.mark.parametrize("case", FIXTURES["cases"], ids=lambda item: item["name"])
def test_shared_fixtures(case):
    matrix = encode_matrix(case["text"], case["ecc"])
    assert matrix["version"] == case["version"]
    assert matrix["mask"] == case["mask"]
    assert matrix["size"] == case["size"]
    assert matrix["usedBits"] == case["usedBits"]
    assert matrix_fingerprint(matrix) == case["sha256"]
    assert matrix["quiet"] >= 4


def test_url_and_payload_rules():
    assert normalize_url("example.ru") == "https://example.ru"
    assert normalize_url("пример.рф") == "https://xn--e1afmkfd.xn--p1ai"
    assert normalize_url("HTTP://X.COM") == "http://x.com"
    with pytest.raises(ValueError):
        normalize_url("javascript:alert(1)")
    with pytest.raises(ValueError):
        normalize_url("data:text/html,hi")
    host = load_provisional()["paymentHost"]
    link = f"https://{host}/AS1000670LSS7DN18SJQDNP4B05KLJL2"
    assert build_payload("payment", {"url": link}) == link
    with pytest.raises(ValueError):
        build_payload("payment", {"url": f"https://{host}/"})
    with pytest.raises(ValueError):
        build_payload("payment", {"url": "40817810099910004312"})
    assert build_payload("gs1", {"gtin": "0001234560001"}) == "https://id.gs1.org/01/00012345600012"
    assert build_payload(
        "crypto", {"coin": "bitcoin", "address": "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa"}
    ).startswith("bitcoin:")
    assert build_payload("mark", {"text": "010460000000000021"}) == "010460000000000021"
    assert load_provisional()["extraSymbols"] is False
    assert load_provisional()["defaultEcc"] == "M"
    assert encode_matrix("https://example.com", logo=True)["ecc"] == "H"


def test_golden_formats_round_trip():
    text = "https://example.com"
    matrix = encode_matrix(text)
    style = {
        "foreground": "#000000",
        "background": "#ffffff",
        "gradientTo": None,
        "module": "square",
        "eye": "square",
        "frameText": "",
        "transparent": False,
        "logoScale": 0,
        "logoPng": b"",
    }
    for fmt in ("png", "jpg", "webp", "gif"):
        blob = render_matrix(matrix, style, fmt, 512)
        assert _decode(Image.open(io.BytesIO(blob))) == text
    svg = render_matrix(matrix, style, "svg", 512).decode("utf-8")
    assert "watermark" not in svg.lower()
    assert (
        _decode(
            _raster_from_rects(
                render_matrix(matrix, style, "pdf", 512),
                r"([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+) re f",
            )
        )
        == text
    )
    assert (
        _decode(
            _raster_from_rects(
                render_matrix(matrix, style, "eps", 512),
                r"([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+) rectfill",
            )
        )
        == text
    )
    gradient = {**style, "gradientTo": "#003366"}
    assert _decode(Image.open(io.BytesIO(render_matrix(matrix, gradient, "png", 640)))) == text
    logo = Image.new("RGB", (24, 24), "white")
    ImageDraw.Draw(logo).rectangle((4, 4, 20, 20), fill="black")
    buf = io.BytesIO()
    logo.save(buf, "PNG")
    with_logo = {**style, "logoPng": buf.getvalue(), "logoScale": 0.16}
    marked = encode_matrix(text, logo=True)
    assert _decode(Image.open(io.BytesIO(render_matrix(marked, with_logo, "png", 640)))) == text
    archive = render_matrix(matrix, style, "zip", 256)
    names = zipfile.ZipFile(io.BytesIO(archive)).namelist()
    assert "code.svg" in names and "code.eps" in names


@pytest.mark.django_db
def test_anonymous_render_endpoint_and_limit():
    client = Client()
    response = client.post(
        "/api/v1/render",
        data={"kind": "url", "fields": {"url": "example.com"}, "format": "png", "pixels": 256},
        content_type="application/json",
    )
    assert response.status_code == 200
    assert response["Content-Type"].startswith("image/png")
    assert _decode(Image.open(io.BytesIO(response.content))) == "https://example.com"
    rejected = client.post(
        "/api/v1/render",
        data={"kind": "url", "fields": {"url": "javascript:alert(1)"}, "format": "svg"},
        content_type="application/json",
    )
    assert rejected.status_code == 422
    assert "javascript" not in rejected.content.decode()
    reset_counters()
    rules = '{"render": {"path_prefix": "/api/v1/render", "limit": 1, "window_seconds": 60}}'
    with override_settings(RATELIMIT_RULES=rules):
        reset_counters()
        assert (
            client.post(
                "/api/v1/render",
                data={"kind": "text", "fields": {"text": "a"}, "format": "svg"},
                content_type="application/json",
            ).status_code
            == 200
        )
        blocked = client.post(
            "/api/v1/render",
            data={"kind": "text", "fields": {"text": "a"}, "format": "svg"},
            content_type="application/json",
        )
        assert blocked.status_code == 429


def test_render_log_omits_the_payload(caplog):
    secret = "WIFI:T:WPA;S:hidden;P:s3cret-value;H:false;;"
    with caplog.at_level("INFO", logger="qr.tasks"):
        render_request({"kind": "text", "fields": {"text": secret}, "format": "svg"})
    from infrastructure.queue import queue_from_settings

    with caplog.at_level("INFO", logger="qr.tasks"):
        queue_from_settings().enqueue(
            "render_static", {"kind": "text", "fields": {"text": secret}, "format": "svg"}
        )
    assert "s3cret-value" not in caplog.text
