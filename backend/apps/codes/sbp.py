"""SBP payload check. The service only accepts a link the bank already issued.

Nothing here assembles a payment-host URL from an account, a BIK, or a name.
"""

from __future__ import annotations

from urllib.parse import urlsplit

from apps.codes.provisional import load_provisional

_REQUISITE_KEYS = {
    "name",
    "personalacc",
    "personal_acc",
    "bankname",
    "bic",
    "bik",
    "correspacc",
    "sum",
    "purpose",
    "payeeinn",
    "inn",
    "kpp",
    "cbc",
    "kbk",
    "oktmo",
}


def sbp_from_requisites(_fields: dict) -> str:
    """There is no generator. Calling this is the prohibited path."""
    raise ValueError("sbp-requisites")


def accept_sbp(fields: dict) -> str:
    if not isinstance(fields, dict):
        raise ValueError("payment")
    for key, value in fields.items():
        if str(key).lower() in _REQUISITE_KEYS and str(value or "").strip():
            raise ValueError("sbp-requisites")
    raw = str(fields.get("url", "")).strip()
    if "ST0001" in raw.upper() or "PERSONALACC=" in raw.upper():
        raise ValueError("sbp-requisites")
    from apps.codes.payloads import normalize_url

    url = normalize_url(raw)
    parts = urlsplit(url)
    host = load_provisional()["paymentHost"]
    if (
        parts.username
        or parts.scheme != "https"
        or parts.hostname != host
        or parts.path in {"", "/"}
    ):
        raise ValueError("payment")
    return url
