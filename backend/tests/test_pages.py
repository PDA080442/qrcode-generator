import re
from pathlib import Path

import pytest
from django.test import Client

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = ROOT / "backend" / "templates"
CYRILLIC = re.compile(r"[А-Яа-яЁё]")
TAG = re.compile(r"""\{%\s*t\s+(['"])([^'"]+)\1""")


@pytest.mark.django_db
def test_indexable_pages_and_english_switch():
    client = Client()
    landing = client.get("/")
    assert landing.status_code == 200
    text = landing.content.decode()
    assert "динамические коды" in text
    assert landing["X-Robots-Tag"] == "noindex, nofollow"
    assert 'name="robots" content="noindex, nofollow"' in text
    english = client.get("/?lang=en")
    english_text = english.content.decode()
    assert "static and dynamic codes" in english_text
    assert "динамические коды" not in english_text
    fresh = Client()
    assert fresh.get("/legal/privacy/").status_code == 200
    assert fresh.get("/legal/offer/").status_code == 200
    assert "не является юридическим документом" in fresh.get("/legal/privacy/").content.decode()


@pytest.mark.django_db
def test_language_cookie_overrides_the_browser_language():
    client = Client()
    chosen = client.get("/?lang=ru", HTTP_ACCEPT_LANGUAGE="en")
    assert chosen.cookies["qr_lang"].value == "ru"
    assert "динамические коды" in chosen.content.decode()
    stayed = client.get("/legal/privacy/", HTTP_ACCEPT_LANGUAGE="en")
    assert "не является юридическим документом" in stayed.content.decode()


@pytest.mark.django_db
def test_robots_and_sitemap_skip_the_app():
    client = Client()
    robots = client.get("/robots.txt")
    assert robots.status_code == 200
    body = robots.content.decode()
    assert "Disallow: /" in body
    assert "Disallow: /app/" in body
    assert "Disallow: /support/" in body
    assert "Disallow: /staff-console/" in body
    assert "Disallow: /r/" in body
    assert "Disallow: /s/" in body
    assert "Disallow: /status/" in body
    assert "Sitemap: http://testserver/sitemap.xml" in body
    sitemap = client.get("/sitemap.xml").content.decode()
    assert "http://testserver/" in sitemap
    assert "/legal/privacy/" in sitemap
    assert "/legal/offer/" in sitemap
    assert "/help/" in sitemap
    assert "/app/" not in sitemap
    assert "/r/" not in sitemap


@pytest.mark.django_db
def test_html_404_is_noindex_and_api_404_is_json():
    missing = Client().get("/missing-page")
    assert missing.status_code == 404
    assert missing["X-Robots-Tag"] == "noindex, nofollow"
    assert "Страница не найдена" in missing.content.decode()
    api = Client().get("/api/does-not-exist")
    assert api.status_code == 404
    assert api.json()["code"] == "not_found"


@pytest.mark.django_db
def test_help_page_and_open_graph_image():
    page = Client().get("/help/")
    assert page.status_code == 200
    text = page.content.decode()
    assert "не выдаёт идентификатор СБП" in text
    assert 'id="scan"' in text
    assert 'id="print"' in text
    assert 'id="size"' in text
    assert "не является гарантией" in text
    assert 'property="og:image"' in text
    assert "og.png" in text
    landing = Client().get("/")
    assert 'property="og:image"' in landing.content.decode()
    assert "og.png" in landing.content.decode()
    image = (ROOT / "backend" / "static" / "og.png").read_bytes()
    assert image.startswith(b"\x89PNG\r\n\x1a\n")


def test_templates_keep_copy_in_the_dictionary():
    from infrastructure.messages import MESSAGES

    for path in TEMPLATES.rglob("*.html"):
        text = path.read_text(encoding="utf-8")
        assert CYRILLIC.search(text) is None, path.name
        for match in TAG.finditer(text):
            key = match.group(2)
            assert key in MESSAGES["ru"]
            assert key in MESSAGES["en"]


@pytest.mark.django_db
def test_contact_comes_from_configuration():
    from django.test import override_settings

    missing = Client().get("/")
    assert "Контакт проекта не задан" in missing.content.decode()
    with override_settings(PROJECT_CONTACT_EMAIL="owner@example.invalid"):
        present = Client().get("/")
    assert "owner@example.invalid" in present.content.decode()
