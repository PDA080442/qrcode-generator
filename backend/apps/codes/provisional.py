"""Provisional encoding settings. Numbers here are not locked product decisions."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

_PATH = Path(__file__).resolve().parents[3] / "shared" / "qr-provisional.json"


@lru_cache(maxsize=1)
def load_provisional() -> dict:
    return json.loads(_PATH.read_text(encoding="utf-8"))
