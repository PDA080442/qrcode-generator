"""Rule order: the first match wins. A miss falls through to the default URL."""

from __future__ import annotations

import hashlib
from datetime import datetime

from django.utils import timezone


def bucket(key: str, scan_count: int) -> int:
    digest = hashlib.sha256(f"{key}:{scan_count}".encode()).hexdigest()
    return int(digest[:8], 16) % 100


def device_name(ua: str) -> str:
    low = ua.lower()
    if "iphone" in low or "ipad" in low:
        return "ios"
    if "android" in low:
        return "android"
    return "other"


def os_name(ua: str) -> str:
    low = ua.lower()
    if "android" in low:
        return "android"
    if "iphone" in low or "ipad" in low:
        return "ios"
    if "windows" in low:
        return "windows"
    if "mac os" in low or "macintosh" in low:
        return "mac"
    return "other"


def language_name(header: str) -> str:
    token = header.split(",", 1)[0].split(";", 1)[0].strip().lower()
    return token.split("-", 1)[0]


def _minutes(value: str) -> int | None:
    parts = value.split(":")
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        return None
    hour, minute = int(parts[0]), int(parts[1])
    if hour > 23 or minute > 59:
        return None
    return hour * 60 + minute


def _in_time(match: dict, now: datetime) -> bool:
    start = _minutes(str(match.get("start", "")))
    end = _minutes(str(match.get("end", "")))
    if start is None or end is None:
        return False
    current = now.hour * 60 + now.minute
    if start <= end:
        return start <= current < end
    return current >= start or current < end


def choose(
    rules: list,
    default_url: str,
    *,
    key: str,
    scan_count: int,
    ua: str,
    language: str,
    geo: str,
    now: datetime | None = None,
) -> str:
    moment = now or timezone.now()
    rolled = bucket(key, scan_count)
    ab_at = 0
    for rule in rules:
        if not isinstance(rule, dict):
            continue
        kind = rule.get("kind")
        match = rule.get("match") if isinstance(rule.get("match"), dict) else {}
        url = str(rule.get("url") or "")
        if kind == "ab":
            try:
                weight = int(match.get("weight") or 0)
            except (TypeError, ValueError):
                weight = 0
            end = min(100, ab_at + max(0, weight))
            if ab_at <= rolled < end and url:
                return url
            ab_at = end
            continue
        if kind == "device" and device_name(ua) == match.get("value") and url:
            return url
        if kind == "os" and os_name(ua) == match.get("value") and url:
            return url
        if kind == "language" and language == str(match.get("value") or "") and url:
            return url
        if kind == "geo" and geo and geo == str(match.get("value") or "") and url:
            return url
        if kind == "time" and _in_time(match, moment) and url:
            return url
        if kind == "scans":
            try:
                minimum = int(match.get("min") or 0)
            except (TypeError, ValueError):
                minimum = 0
            if scan_count >= minimum and url:
                return url
    return default_url
