import json
import logging
from logging.handlers import RotatingFileHandler

import pytest
from django.test import Client

from infrastructure.logging import JsonFormatter, SensitiveFilter, build_logging_config, redact_text


def test_redacts_qr_payloads_secrets_and_payment_strings():
    secret_vcard = "BEGIN:VCARD\nFN:Hidden Person\nEND:VCARD"
    secret_wifi = "WIFI:T:WPA;S:Cafe;P:super-secret;;"
    payment = "ST00012|Name=Ivan|PersonalAcc=40817810|BIC=044525225"
    text = redact_text(f"see {secret_vcard} and {secret_wifi} and {payment} Bearer abc.def")
    assert "Hidden Person" not in text
    assert "super-secret" not in text
    assert "40817810" not in text
    assert "abc.def" not in text
    redacted_path = redact_text("Not Found: /r/printed-key")
    assert "printed-key" not in redacted_path
    assert "/r/<key>" in redacted_path
    assert redact_text("already /r/<key>") == "already /r/<key>"

    record = logging.LogRecord(
        name="qr.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="payload %s",
        args=({"password": "hunter2", "note": secret_vcard},),
        exc_info=None,
    )
    assert SensitiveFilter().filter(record)
    formatted = JsonFormatter().format(record)
    assert "hunter2" not in formatted
    assert "Hidden Person" not in formatted
    json.loads(formatted)


def test_rotating_handler_is_configured_and_redacts(tmp_path):
    config = build_logging_config(str(tmp_path), "INFO", 200, 2)
    assert config["handlers"]["file"]["class"].endswith("RotatingFileHandler")
    assert config["handlers"]["file"]["backupCount"] == 2

    handler = RotatingFileHandler(
        tmp_path / "app.log", maxBytes=180, backupCount=2, encoding="utf-8"
    )
    handler.setFormatter(JsonFormatter())
    handler.addFilter(SensitiveFilter())
    logger = logging.getLogger("qr.test.rotate")
    logger.handlers = [handler]
    logger.propagate = False
    logger.setLevel(logging.INFO)
    secret = "BEGIN:VCARD\nFN:Hidden Person\nEND:VCARD"
    for index in range(40):
        logger.info("line %s %s", index, secret)
    handler.close()
    combined = "".join(path.read_text(encoding="utf-8") for path in tmp_path.iterdir())
    assert "Hidden Person" not in combined
    assert len(list(tmp_path.glob("app.log*"))) >= 2


@pytest.mark.django_db
def test_access_log_drops_query_and_redirect_key():
    records = []

    class Capture(logging.Handler):
        def emit(self, record):
            records.append(record)

    handler = Capture()
    logger = logging.getLogger("qr.access")
    logger.addHandler(handler)
    try:
        Client().get("/r/printed-key?payload=BEGIN:VCARD%0AFN:Hidden%0AEND:VCARD")
    finally:
        logger.removeHandler(handler)
    formatted = "\n".join(JsonFormatter().format(record) for record in records)
    assert "printed-key" not in formatted
    assert "Hidden" not in formatted
    assert "payload=" not in formatted
    assert "/r/<key>" in formatted


def test_middleware_does_not_read_the_request_body():
    from pathlib import Path

    text = Path("infrastructure/middleware.py").read_text(encoding="utf-8")
    assert "request.body" not in text
    assert "request.POST" not in text
