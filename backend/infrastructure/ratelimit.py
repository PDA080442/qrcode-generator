"""Rate-limit counter stores and rule parsing.

Numeric limits are configuration (OD-33). An empty rule set enforces nothing.
"""

from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


@dataclass(frozen=True)
class Rule:
    name: str
    path_prefix: str
    limit: int
    window_seconds: int


@dataclass
class _Bucket:
    start: float
    count: int


class MemoryCounterStore:
    backend_name = "memory"

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, _Bucket] = {}

    def incr(self, key: str, window_seconds: int) -> tuple[int, int]:
        now = time.monotonic()
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None or now - bucket.start >= window_seconds:
                bucket = _Bucket(start=now, count=0)
                self._buckets[key] = bucket
            bucket.count += 1
            retry_after = max(1, int(window_seconds - (now - bucket.start)))
            return bucket.count, retry_after


class RedisCounterStore:
    """Optional counter store. Selected only when RATELIMIT_BACKEND=redis."""

    backend_name = "redis"

    def __init__(self, url: str) -> None:
        if not url:
            raise ImproperlyConfigured("REDIS_URL is required when RATELIMIT_BACKEND=redis")
        import redis

        self._redis = redis.Redis.from_url(url)

    def incr(self, key: str, window_seconds: int) -> tuple[int, int]:
        pipe = self._redis.pipeline()
        pipe.incr(key)
        pipe.ttl(key)
        count, ttl = pipe.execute()
        if count == 1 or ttl < 0:
            self._redis.expire(key, window_seconds)
            ttl = window_seconds
        return int(count), max(1, int(ttl))


_store: MemoryCounterStore | RedisCounterStore | None = None
_store_key: tuple[str, str] | None = None


def parse_rules(raw: str) -> list[Rule]:
    text = (raw or "").strip()
    if text in {"", "{}"}:
        return []
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ImproperlyConfigured("RATELIMIT_RULES must be JSON") from exc
    if not isinstance(data, dict):
        raise ImproperlyConfigured("RATELIMIT_RULES must be a JSON object")
    rules: list[Rule] = []
    for name, spec in data.items():
        if not isinstance(spec, dict):
            raise ImproperlyConfigured(f"RATELIMIT_RULES[{name}] must be an object")
        try:
            rules.append(
                Rule(
                    name=str(name),
                    path_prefix=str(spec["path_prefix"]),
                    limit=int(spec["limit"]),
                    window_seconds=int(spec["window_seconds"]),
                )
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ImproperlyConfigured(f"RATELIMIT_RULES[{name}] is incomplete") from exc
        if rules[-1].limit < 1 or rules[-1].window_seconds < 1:
            raise ImproperlyConfigured(f"RATELIMIT_RULES[{name}] limits must be positive")
        if not rules[-1].path_prefix.startswith("/"):
            raise ImproperlyConfigured(f"RATELIMIT_RULES[{name}] path_prefix must start with /")
    rules.sort(key=lambda rule: len(rule.path_prefix), reverse=True)
    return rules


def match_rule(path: str, rules: list[Rule]) -> Rule | None:
    for rule in rules:
        if path.startswith(rule.path_prefix):
            return rule
    return None


def get_store():
    global _store, _store_key
    backend = settings.RATELIMIT_BACKEND
    url = settings.REDIS_URL
    key = (backend, url)
    if _store is not None and _store_key == key:
        return _store
    if backend == "memory":
        _store = MemoryCounterStore()
    elif backend == "redis":
        _store = RedisCounterStore(url)
    else:
        raise ImproperlyConfigured("RATELIMIT_BACKEND must be memory or redis")
    _store_key = key
    return _store


def reset_counters() -> None:
    global _store, _store_key
    _store = None
    _store_key = None


def client_identity(request) -> str:
    if settings.TRUST_PROXY:
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if forwarded:
            return forwarded.split(",", 1)[0].strip() or "unknown"
    return request.META.get("REMOTE_ADDR", "unknown") or "unknown"
