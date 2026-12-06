"""Store an uploaded file under a random key after the checker accepts it."""

from __future__ import annotations

import hashlib
import os
import secrets

from apps.codes.models import Asset
from infrastructure.inspect import inspector_from_settings
from infrastructure.storage import storage_from_settings

KIND_OF = {
    "image/png": "image",
    "image/jpeg": "image",
    "image/webp": "image",
    "image/gif": "image",
    "application/pdf": "pdf",
    "audio/mpeg": "audio",
    "audio/wav": "audio",
    "video/mp4": "video",
    "video/webm": "video",
}


def _display_name(raw: str) -> str:
    base = os.path.basename(raw or "").replace("\x00", "")
    cleaned = "".join(ch for ch in base if ch.isalnum() or ch in {".", "-", "_"})
    return cleaned[:80]


def store_upload(user, data: bytes, content_type: str, original: str):
    status, cleaned, content_type = inspector_from_settings().scan(data, content_type)
    digest = hashlib.sha256(cleaned).hexdigest()
    existing = Asset.objects.filter(owner=user, sha256=digest, status="clean").first()
    if existing is not None:
        return existing
    key = f"assets/{user.pk}/{secrets.token_hex(16)}"
    storage_from_settings().put(key, cleaned, content_type)
    return Asset.objects.create(
        owner=user,
        kind=KIND_OF[content_type],
        size=len(cleaned),
        sha256=digest,
        storage_key=key,
        content_type=content_type,
        status=status,
        original_name=_display_name(original),
    )
