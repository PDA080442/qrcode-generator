"""Short cache for hot keys. Writes drop the entry so a new target is visible at once."""

from __future__ import annotations

import time

from django.conf import settings

_store: dict[str, tuple[float, dict]] = {}


def get_entry(key: str) -> dict | None:
    ttl = settings.REDIRECT_CACHE_SECONDS
    if ttl <= 0:
        return None
    found = _store.get(key)
    if found is None or found[0] < time.monotonic():
        _store.pop(key, None)
        return None
    return found[1]


def put_entry(key: str, payload: dict) -> None:
    ttl = settings.REDIRECT_CACHE_SECONDS
    if ttl <= 0:
        return
    _store[key] = (time.monotonic() + ttl, payload)


def drop_entry(key: str) -> None:
    _store.pop(key, None)


def clear_cache() -> None:
    _store.clear()
