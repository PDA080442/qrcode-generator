import json

import pytest
from django.test import Client, RequestFactory

from infrastructure.messages import translate


@pytest.mark.django_db
def test_meta_and_openapi():
    client = Client()
    meta = client.get("/api/v1/meta")
    assert meta.status_code == 200
    assert meta.json()["version"]
    assert "build" in meta.json()

    schema = client.get("/api/v1/openapi.json")
    assert schema.status_code == 200
    document = schema.json()
    assert document["openapi"].startswith("3.")
    dumped = json.dumps(document)
    assert "/meta" in dumped
    assert "unpkg.com" not in dumped
    assert "cdn" not in dumped.lower()


@pytest.mark.django_db
def test_unknown_api_path_uses_the_error_envelope():
    response = Client().get("/api/v1/missing", HTTP_X_REQUEST_ID="req-phase1")
    assert response.status_code == 404
    body = response.json()
    assert set(body) == {"code", "message", "fields", "request_id"}
    assert body["code"] == "not_found"
    assert body["fields"] == {}
    assert body["message"] == translate("ru", "errors.not_found")
    assert body["request_id"] == "req-phase1"
    assert response["X-Request-ID"] == "req-phase1"


@pytest.mark.django_db
def test_api_message_follows_accept_language():
    response = Client().get("/api/v1/missing", HTTP_ACCEPT_LANGUAGE="en-US,en;q=0.8")
    assert response.json()["message"] == translate("en", "errors.not_found")


def test_server_error_does_not_leak_the_exception():
    from apps.pages.views import server_error

    request = RequestFactory().get("/api/v1/meta")
    request.request_id = "err-phase1"
    response = server_error(request)
    assert response.status_code == 500
    body = json.loads(response.content)
    assert body["code"] == "internal_error"
    assert body["request_id"] == "err-phase1"
    assert "Traceback" not in response.content.decode()


def test_message_catalogs_match():
    from infrastructure.messages import MESSAGES

    assert set(MESSAGES) == {"ru", "en"}
    assert set(MESSAGES["ru"]) == set(MESSAGES["en"])
    for key, value in MESSAGES["ru"].items():
        assert value.strip()
        assert MESSAGES["en"][key].strip()
