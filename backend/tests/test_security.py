import pytest
from django.test import Client, override_settings


@pytest.mark.django_db
def test_security_headers_on_a_public_page():
    response = Client().get("/")
    assert response.status_code == 200
    assert response["X-Content-Type-Options"] == "nosniff"
    assert response["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert response["X-Frame-Options"] == "DENY"
    csp = response["Content-Security-Policy"]
    assert "default-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert "Strict-Transport-Security" not in response


@pytest.mark.django_db
@override_settings(ENABLE_HSTS=True)
def test_hsts_only_on_https():
    client = Client()
    insecure = client.get("/healthz")
    assert "Strict-Transport-Security" not in insecure
    secure = client.get("/healthz", secure=True)
    assert "max-age=" in secure["Strict-Transport-Security"]


@pytest.mark.django_db
@override_settings(TRUST_PROXY=False, ENABLE_HSTS=True)
def test_forwarded_proto_is_ignored_without_trust():
    response = Client().get("/healthz", HTTP_X_FORWARDED_PROTO="https")
    assert "Strict-Transport-Security" not in response


@pytest.mark.django_db
@override_settings(EMBED_FRAME_PATHS=["/embed/"], FRAME_ANCESTORS="https://frames.example.invalid")
def test_iframe_policy_can_be_opened_for_a_configured_prefix():
    response = Client().get("/embed/preview")
    assert "X-Frame-Options" not in response
    assert "frame-ancestors https://frames.example.invalid" in response["Content-Security-Policy"]


@pytest.mark.django_db
def test_cors_is_closed_by_default():
    response = Client().get("/healthz", HTTP_ORIGIN="https://example.invalid")
    assert "Access-Control-Allow-Origin" not in response


@pytest.mark.django_db
@override_settings(
    CORS_ALLOWED_ORIGINS=["https://app.example.invalid"], CORS_ALLOW_CREDENTIALS=True
)
def test_cors_allows_only_configured_origins():
    client = Client()
    allowed = client.get("/healthz", HTTP_ORIGIN="https://app.example.invalid")
    assert allowed["Access-Control-Allow-Origin"] == "https://app.example.invalid"
    blocked = client.get("/healthz", HTTP_ORIGIN="https://other.example.invalid")
    assert "Access-Control-Allow-Origin" not in blocked


@pytest.mark.django_db
def test_app_and_redirect_are_noindex():
    client = Client()
    app = client.get("/app/")
    assert app["X-Robots-Tag"] == "noindex, nofollow"
    missing = client.get("/r/not-a-real-key")
    assert missing.status_code == 404
    assert missing["X-Robots-Tag"] == "noindex, nofollow"
    assert "not-a-real-key" not in missing.content.decode()


@pytest.mark.django_db
def test_static_content_type_has_no_quoted_charset():
    response = Client().get("/static/site.css")
    assert response.status_code == 200
    assert response["Content-Type"] == "text/css; charset=utf-8"


def test_debug_defaults_to_false():
    from django.conf import settings

    assert settings.DEBUG is False
    assert settings.CORS_ALLOW_ALL_ORIGINS is False
