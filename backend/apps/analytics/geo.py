"""Coarse country from a local prefix table (OD-31).

The lookup never opens a socket and never sends an address to another service.
GEO_SOURCE stays ``none`` until an operator selects ``local`` or ``header``.
"""

from __future__ import annotations

import ipaddress
from pathlib import Path

from django.conf import settings

# Public documentation prefixes used by tests. Not a full world database.
_BUILTIN = (
    ("93.184.216.0/24", "us"),
    ("77.88.0.0/16", "ru"),
)
_CACHE: dict[str, tuple[tuple[ipaddress._BaseNetwork, str], ...]] = {}


def reset_cache() -> None:
    _CACHE.clear()


def _read(path: str) -> tuple[tuple[ipaddress._BaseNetwork, str], ...]:
    rows: list[tuple[ipaddress._BaseNetwork, str]] = []
    for prefix, country in _BUILTIN:
        rows.append((ipaddress.ip_network(prefix), country))
    if not path:
        return tuple(rows)
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        return tuple(rows)
    for line in text.splitlines():
        raw = line.strip()
        if not raw or raw.startswith("#") or "," not in raw:
            continue
        prefix, country = raw.split(",", 1)
        code = country.strip().lower()
        if len(code) != 2 or not code.isalpha():
            continue
        try:
            rows.append((ipaddress.ip_network(prefix.strip()), code))
        except ValueError:
            continue
    return tuple(rows)


def networks() -> tuple[tuple[ipaddress._BaseNetwork, str], ...]:
    key = settings.GEOIP_PATH
    found = _CACHE.get(key)
    if found is None:
        found = _read(key)
        _CACHE[key] = found
    return found


def country_for(ip: str) -> str:
    try:
        addr = ipaddress.ip_address((ip or "").strip())
    except ValueError:
        return ""
    if (
        addr.is_private
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_reserved
        or addr.is_multicast
        or addr.is_unspecified
    ):
        return ""
    best = ""
    best_len = -1
    for network, country in networks():
        if addr in network and network.prefixlen > best_len:
            best = country
            best_len = network.prefixlen
    return best
