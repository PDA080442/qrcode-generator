"""Static payload builders. The same strings are asserted from the browser."""

from __future__ import annotations

import hashlib
import re
from urllib.parse import quote, urlsplit, urlunsplit

_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_SLUG = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
_GTIN_BODY = re.compile(r"^\d{13}$")
_GS1_PART = re.compile(r"^[A-Za-z0-9-]{1,20}$")
_STAMP = re.compile(r"^\d{8}T\d{6}Z$")

_BASE58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
_BECH32 = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
_SOCIAL = {
    "vk": "https://vk.com/{value}",
    "telegram": "https://t.me/{value}",
    "instagram": "https://instagram.com/{value}",
    "youtube": "https://www.youtube.com/@{value}",
    "rutube": "https://rutube.ru/video/{value}",
    "vkvideo": "https://vk.com/video{value}",
}


def normalize_url(raw: str) -> str:
    text = (raw or "").strip()
    if not text:
        raise ValueError("empty")
    lowered = text.lower()
    if lowered.startswith("javascript:") or lowered.startswith("data:"):
        raise ValueError("scheme")
    if "://" not in text:
        text = "https://" + text
    try:
        parts = urlsplit(text)
    except ValueError as exc:
        raise ValueError("scheme") from exc
    scheme = parts.scheme.lower()
    if scheme in {"javascript", "data"} or scheme not in {"http", "https"}:
        raise ValueError("scheme")
    host = parts.hostname
    if not host:
        raise ValueError("host")
    host_ascii = host.encode("idna").decode("ascii").lower()
    netloc = host_ascii
    if parts.port:
        netloc = f"{host_ascii}:{parts.port}"
    if parts.username:
        auth = parts.username
        if parts.password:
            auth = f"{auth}:{parts.password}"
        netloc = f"{auth}@{netloc}"
    return urlunsplit((scheme, netloc, parts.path or "", parts.query, parts.fragment))


def _escape_wifi(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace(":", "\\:")
        .replace('"', '\\"')
    )


def _escape_text(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
        .replace(",", "\\,")
        .replace(";", "\\;")
    )


def _phone(raw: str) -> str:
    digits = "".join(ch for ch in raw if ch.isdigit())
    if digits.startswith("8"):
        digits = "7" + digits[1:]
    if len(digits) != 11 or not digits.startswith("7"):
        raise ValueError("phone")
    return "+" + digits


def _sha256(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


def _b58decode(text: str) -> bytes:
    if not text or any(ch not in _BASE58 for ch in text):
        raise ValueError("address")
    value = 0
    for ch in text:
        value = value * 58 + _BASE58.index(ch)
    full = value.to_bytes((value.bit_length() + 7) // 8, "big") or b"\x00"
    pad = len(text) - len(text.lstrip("1"))
    return b"\x00" * pad + full


def _btc_base58(address: str) -> None:
    try:
        raw = _b58decode(address)
    except ValueError:
        raise ValueError("address") from None
    if len(raw) < 5 or raw[0] not in {0x00, 0x05}:
        raise ValueError("address")
    body, check = raw[:-4], raw[-4:]
    if _sha256(_sha256(body))[:4] != check:
        raise ValueError("address")


def _bech32_polymod(values: list[int]) -> int:
    generator = (0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3)
    chk = 1
    for value in values:
        top = chk >> 25
        chk = ((chk & 0x1FFFFFF) << 5) ^ value
        for i in range(5):
            if (top >> i) & 1:
                chk ^= generator[i]
    return chk


def _bech32_hrp_expand(hrp: str) -> list[int]:
    return [ord(ch) >> 5 for ch in hrp] + [0] + [ord(ch) & 31 for ch in hrp]


def _btc_bech32(address: str) -> None:
    if address.lower() != address and address.upper() != address:
        raise ValueError("address")
    text = address.lower()
    if not text.startswith("bc1"):
        raise ValueError("address")
    hrp, data = text.rsplit("1", 1)
    if hrp != "bc" or not data or any(ch not in _BECH32 for ch in data):
        raise ValueError("address")
    values = [_BECH32.index(ch) for ch in data]
    if _bech32_polymod(_bech32_hrp_expand(hrp) + values) != 1:
        raise ValueError("address")


def _crypto_address(coin: str, address: str) -> str:
    text = address.strip()
    if coin == "bitcoin":
        if text.lower().startswith("bc1"):
            _btc_bech32(text)
        else:
            _btc_base58(text)
        return "bitcoin:" + text
    if coin == "ethereum":
        if not re.fullmatch(r"0x[0-9a-fA-F]{40}", text):
            raise ValueError("address")
        return "ethereum:" + text
    raise ValueError("coin")


def _gtin14(body: str) -> str:
    digits = body.strip()
    if not _GTIN_BODY.fullmatch(digits):
        raise ValueError("gtin")
    total = 0
    for index, ch in enumerate(reversed(digits)):
        weight = 3 if index % 2 == 0 else 1
        total += int(ch) * weight
    check = (10 - (total % 10)) % 10
    return digits + str(check)


def build_payload(kind: str, fields: dict) -> str:
    if not isinstance(fields, dict):
        raise ValueError("fields")
    if kind == "text":
        text = str(fields.get("text", ""))
        if not text.strip():
            raise ValueError("empty")
        return text
    if kind == "url" or kind == "form" or kind == "review":
        return normalize_url(str(fields.get("url", "")))
    if kind == "vcard":
        name = str(fields.get("name", "")).strip()
        if not name:
            raise ValueError("name")
        lines = [
            "BEGIN:VCARD",
            "VERSION:3.0",
            f"N:{_escape_text(name)}",
            f"FN:{_escape_text(name)}",
        ]
        for key, label in (
            ("org", "ORG"),
            ("title", "TITLE"),
            ("note", "NOTE"),
        ):
            value = str(fields.get(key, "")).strip()
            if value:
                lines.append(f"{label}:{_escape_text(value)}")
        phone = str(fields.get("phone", "")).strip()
        if phone:
            lines.append(f"TEL:{_phone(phone)}")
        email = str(fields.get("email", "")).strip()
        if email:
            if not _EMAIL.fullmatch(email):
                raise ValueError("email")
            lines.append(f"EMAIL:{email}")
        site = str(fields.get("site", "")).strip()
        if site:
            lines.append(f"URL:{normalize_url(site)}")
        address = str(fields.get("address", "")).strip()
        if address:
            lines.append(f"ADR:{_escape_text(address)}")
        lines.append("END:VCARD")
        return "\n".join(lines)
    if kind == "wifi":
        ssid = str(fields.get("ssid", ""))
        if not ssid:
            raise ValueError("ssid")
        security = str(fields.get("security", "WPA"))
        if security not in {"WPA", "WEP", "nopass"}:
            raise ValueError("security")
        hidden = "true" if fields.get("hidden") else "false"
        password = str(fields.get("password", ""))
        if security != "nopass" and not password:
            raise ValueError("password")
        return f"WIFI:T:{security};S:{_escape_wifi(ssid)};P:{_escape_wifi(password)};H:{hidden};;"
    if kind == "email":
        address = str(fields.get("email", "")).strip()
        if not _EMAIL.fullmatch(address):
            raise ValueError("email")
        subject = quote(str(fields.get("subject", "")), safe="")
        body = quote(str(fields.get("body", "")), safe="")
        return f"mailto:{address}?subject={subject}&body={body}"
    if kind == "sms":
        number = _phone(str(fields.get("phone", "")))
        body = quote(str(fields.get("body", "")), safe="")
        return f"sms:{number}?body={body}"
    if kind == "tel":
        return "tel:" + _phone(str(fields.get("phone", "")))
    if kind == "geo":
        try:
            lat = float(fields.get("lat"))
            lon = float(fields.get("lon"))
        except (TypeError, ValueError):
            raise ValueError("geo") from None
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError("geo")
        return f"geo:{lat:.6f},{lon:.6f}"
    if kind == "event":
        summary = str(fields.get("summary", "")).strip()
        start = str(fields.get("start", "")).strip()
        end = str(fields.get("end", "")).strip()
        if not summary or not _STAMP.fullmatch(start) or not _STAMP.fullmatch(end) or end < start:
            raise ValueError("event")
        lines = [
            "BEGIN:VEVENT",
            f"SUMMARY:{_escape_text(summary)}",
            f"DTSTART:{start}",
            f"DTEND:{end}",
        ]
        location = str(fields.get("location", "")).strip()
        description = str(fields.get("description", "")).strip()
        if location:
            lines.append(f"LOCATION:{_escape_text(location)}")
        if description:
            lines.append(f"DESCRIPTION:{_escape_text(description)}")
        lines.append("END:VEVENT")
        return "\n".join(lines)
    if kind == "social":
        preset = str(fields.get("preset", ""))
        value = str(fields.get("value", "")).strip()
        if preset == "cz":
            lowered = value.lower()
            if not (lowered.startswith("https://") or lowered.startswith("http://")):
                raise ValueError("url")
            return normalize_url(value)
        if preset in {"max", "discord"}:
            return normalize_url(value)
        if preset == "whatsapp":
            digits = "".join(ch for ch in value if ch.isdigit())
            if not 10 <= len(digits) <= 15:
                raise ValueError("phone")
            return f"https://wa.me/{digits}"
        if preset == "viber":
            return "viber://chat?number=" + _phone(value)
        template = _SOCIAL.get(preset)
        if template is None or not _SLUG.fullmatch(value):
            raise ValueError("preset")
        return template.format(value=value)
    if kind == "crypto":
        return _crypto_address(str(fields.get("coin", "")), str(fields.get("address", "")))
    if kind == "gs1":
        gtin = _gtin14(str(fields.get("gtin", "")))
        path = f"https://id.gs1.org/01/{gtin}"
        batch = str(fields.get("batch", "")).strip()
        serial = str(fields.get("serial", "")).strip()
        if batch:
            if not _GS1_PART.fullmatch(batch):
                raise ValueError("batch")
            path += f"/10/{batch}"
        if serial:
            if not _GS1_PART.fullmatch(serial):
                raise ValueError("serial")
            path += f"/21/{serial}"
        return path
    if kind == "mark":
        text = str(fields.get("text", "")).strip()
        if not text:
            raise ValueError("empty")
        return text
    if kind == "payment":
        from apps.codes.sbp import accept_sbp

        return accept_sbp(fields)
    if kind == "gost":
        from apps.codes.gost import build_gost

        return build_gost(fields)
    raise ValueError("kind")


def is_hex_color(value: str) -> bool:
    return bool(_HEX.fullmatch(value or ""))
