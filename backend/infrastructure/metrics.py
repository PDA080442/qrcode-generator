"""In-process counters. A scraper can be attached later without changing call sites."""

from __future__ import annotations

import threading

_lock = threading.Lock()
_counts: dict[str, int] = {}


def increment(name: str, value: int = 1) -> None:
    with _lock:
        _counts[name] = _counts.get(name, 0) + value


def render() -> str:
    with _lock:
        lines = [f"qr_{name} {count}" for name, count in sorted(_counts.items())]
    if not lines:
        return "\n"
    return "\n".join(lines) + "\n"


def reset_metrics() -> None:
    with _lock:
        _counts.clear()
