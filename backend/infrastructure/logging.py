"""JSON logs with redaction. QR payloads, secrets, and payment strings never pass through."""

from __future__ import annotations

import json
import logging
import re
from contextvars import ContextVar
from datetime import UTC, datetime
from pathlib import Path

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

_REDACTED = "[redacted]"

_SENSITIVE_PARTS = frozenset(
    {
        "password",
        "passwd",
        "secret",
        "token",
        "authorization",
        "cookie",
        "payload",
        "vcard",
        "wifi",
        "ssid",
        "payment",
        "card",
        "pan",
        "cvv",
        "cvc",
        "inn",
        "kpp",
        "bik",
        "bic",
        "account",
        "gost",
        "oktmo",
        "kbk",
        "cbc",
        "personalacc",
        "correspacc",
        "payeeinn",
        "requisites",
        "body",
        "apikey",
        "sessionid",
    }
)

_VCARD = re.compile(r"BEGIN:VCARD.*?END:VCARD", re.IGNORECASE | re.DOTALL)
_WIFI = re.compile(r"WIFI:.*?(?:;;|$)", re.IGNORECASE | re.DOTALL)
_BEARER = re.compile(r"Bearer\s+\S+", re.IGNORECASE)
_PAYMENT = re.compile(r"ST0001\d\|[^\s\"']+")
_GOST_FIELD = re.compile(
    r"(?i)\b(Name|PersonalAcc|BankName|BIC|CorrespAcc|Sum|Purpose|PayeeINN|KPP|CBC|OKTMO)="
    r"[^|\s\"']+"
)
_REDIRECT_KEY = re.compile(r"/r/(?!<key>)([^/?#\s\"'\\<>]+)")
_ASSIGNMENT = re.compile(
    r"(?i)\b(password|passwd|token|secret|payload|authorization|ssid)="
    r"([^&\s]+)"
)

_SAFE_EXTRA = frozenset(
    {
        "event",
        "method",
        "path",
        "status",
        "task",
        "has_input",
        "error_type",
    }
)

_STANDARD_RECORD_KEYS = frozenset(logging.makeLogRecord({}).__dict__) | {
    "message",
    "asctime",
    "request_id",
}


def sensitive_key(key: str) -> bool:
    pieces = set(key.lower().replace("-", "_").split("_"))
    if "api" in pieces and "key" in pieces:
        return True
    return bool(pieces & _SENSITIVE_PARTS)


def redact_text(value: str) -> str:
    value = _VCARD.sub(_REDACTED, value)
    value = _WIFI.sub(_REDACTED, value)
    value = _BEARER.sub("Bearer " + _REDACTED, value)
    value = _PAYMENT.sub(_REDACTED, value)
    value = _GOST_FIELD.sub(lambda match: f"{match.group(1)}={_REDACTED}", value)
    value = _ASSIGNMENT.sub(lambda match: f"{match.group(1)}={_REDACTED}", value)
    value = _REDIRECT_KEY.sub("/r/<key>", value)
    return value


def redact_obj(value):
    if isinstance(value, dict):
        redacted = {}
        for key, item in value.items():
            if sensitive_key(str(key)):
                redacted[key] = _REDACTED
            else:
                redacted[key] = redact_obj(item)
        return redacted
    if isinstance(value, list):
        return [redact_obj(item) for item in value]
    if isinstance(value, tuple):
        return tuple(redact_obj(item) for item in value)
    if isinstance(value, str):
        return redact_text(value)
    return value


class SensitiveFilter(logging.Filter):
    """Drop sensitive values before a record is formatted."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_text(record.msg)
        if isinstance(record.args, dict):
            record.args = {
                key: (_REDACTED if sensitive_key(str(key)) else redact_obj(item))
                for key, item in record.args.items()
            }
        elif isinstance(record.args, tuple):
            record.args = tuple(redact_obj(item) for item in record.args)
        for key, item in list(record.__dict__.items()):
            if key in _STANDARD_RECORD_KEYS:
                continue
            if sensitive_key(key):
                setattr(record, key, _REDACTED)
            elif isinstance(item, str):
                setattr(record, key, redact_text(item))
        return True


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if not getattr(record, "request_id", None):
            record.request_id = request_id_var.get()
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_text(record.getMessage()),
            "request_id": getattr(record, "request_id", None) or request_id_var.get(),
        }
        for key in _SAFE_EXTRA:
            if hasattr(record, key):
                payload[key] = getattr(record, key)
        if record.exc_info and record.exc_info[0] is not None:
            payload["error_type"] = record.exc_info[0].__name__
            payload["error"] = redact_text(self.formatException(record.exc_info))
        return json.dumps(payload, ensure_ascii=False)


def build_logging_config(log_dir: str, level: str, max_bytes: int, backup_count: int) -> dict:
    handlers = ["console"]
    handler_config: dict = {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "json",
            "filters": ["sensitive", "request_id"],
        }
    }
    if log_dir:
        Path(log_dir).mkdir(parents=True, exist_ok=True)
        handlers.append("file")
        handler_config["file"] = {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": str(Path(log_dir) / "app.log"),
            "maxBytes": max_bytes,
            "backupCount": backup_count,
            "encoding": "utf-8",
            "formatter": "json",
            "filters": ["sensitive", "request_id"],
        }
    return {
        "version": 1,
        "disable_existing_loggers": False,
        "filters": {
            "sensitive": {"()": "infrastructure.logging.SensitiveFilter"},
            "request_id": {"()": "infrastructure.logging.RequestIdFilter"},
        },
        "formatters": {
            "json": {"()": "infrastructure.logging.JsonFormatter"},
        },
        "handlers": handler_config,
        "root": {"handlers": handlers, "level": level},
        "loggers": {
            "qr": {"handlers": handlers, "level": level, "propagate": False},
            "django": {"handlers": handlers, "level": level, "propagate": False},
            "django.server": {"handlers": handlers, "level": level, "propagate": False},
        },
    }
