"""Destination checks. The server does not fetch the URL (SSRF stays closed)."""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlsplit

from django.conf import settings

BLOCKED_NAMES = frozenset({"localhost", "metadata", "metadata.google.internal"})
BLOCKED_SUFFIXES = (".localhost", ".local", ".internal")

_resolver = None


def set_resolver(fn) -> None:
    global _resolver
    _resolver = fn


def reset_resolver() -> None:
    global _resolver
    _resolver = None


def _blocked_ip(value: str) -> bool:
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        return False
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None and _blocked_ip(str(mapped)):
        return True
    return bool(
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def _addresses(host: str) -> list[str]:
    if _resolver is not None:
        return list(_resolver(host))
    if settings.DJANGO_ENV == "test":
        raise ValueError("dns")
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise ValueError("dns") from exc
    return [item[4][0] for item in infos]


def check_url(raw: str) -> str:
    if not isinstance(raw, str):
        raise ValueError("scheme")
    text = raw.strip()
    if not text or len(text) > 2000 or any(char in text for char in "\r\n\t\\"):
        raise ValueError("scheme")
    parts = urlsplit(text)
    if parts.scheme not in {"http", "https"} or parts.username or parts.password:
        raise ValueError("scheme")
    host = (parts.hostname or "").rstrip(".").lower()
    if not host or host in BLOCKED_NAMES or host.endswith(BLOCKED_SUFFIXES):
        raise ValueError("host")
    if host.isdigit():
        raise ValueError("host")
    try:
        host.encode("idna")
    except UnicodeError as exc:
        raise ValueError("host") from exc
    try:
        ipaddress.ip_address(host)
        literal = True
    except ValueError:
        literal = False
    if literal:
        if _blocked_ip(host):
            raise ValueError("address")
        return text
    found = _addresses(host)
    if not found or any(_blocked_ip(item) for item in found):
        raise ValueError("address")
    return text
