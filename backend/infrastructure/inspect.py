"""File check adapter (OD-07).

The builtin checker re-encodes images and matches signatures. It is not a
named antivirus product. INSPECT_BACKEND=external is reserved and stays
unconfigured until an endpoint is set.
"""

from __future__ import annotations

import io

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

IMAGE_TYPES = {
    "image/png": "PNG",
    "image/jpeg": "JPEG",
    "image/webp": "WEBP",
    "image/gif": "GIF",
}
OTHER_TYPES = {
    "application/pdf": "pdf",
    "audio/mpeg": "audio",
    "audio/wav": "audio",
    "video/mp4": "video",
    "video/webm": "video",
}


def _magic_ok(content_type: str, data: bytes) -> bool:
    if content_type == "image/png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if content_type == "image/jpeg":
        return data.startswith(b"\xff\xd8\xff")
    if content_type == "image/gif":
        return data.startswith((b"GIF87a", b"GIF89a"))
    if content_type == "image/webp":
        return data.startswith(b"RIFF") and data[8:12] == b"WEBP"
    if content_type == "application/pdf":
        return data.startswith(b"%PDF-")
    if content_type == "audio/mpeg":
        return data.startswith(b"ID3") or data[:2] in {b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"}
    if content_type == "audio/wav":
        return data.startswith(b"RIFF") and data[8:12] == b"WAVE"
    if content_type == "video/webm":
        return data.startswith(b"\x1a\x45\xdf\xa3")
    if content_type == "video/mp4":
        return len(data) > 12 and data[4:8] == b"ftyp"
    return False


def _reencode_image(data: bytes, content_type: str) -> bytes:
    from PIL import Image

    image = Image.open(io.BytesIO(data))
    image.load()
    fmt = IMAGE_TYPES[content_type]
    if fmt == "JPEG" and image.mode != "RGB":
        image = image.convert("RGB")
    elif fmt == "PNG" and image.mode not in {"RGB", "RGBA", "P", "L"}:
        image = image.convert("RGBA")
    out = io.BytesIO()
    options: dict = {}
    if fmt == "JPEG":
        options["quality"] = 90
    image.save(out, format=fmt, **options)
    return out.getvalue()


class BuiltinInspector:
    name = "builtin"

    def scan(self, data: bytes, content_type: str) -> tuple[str, bytes, str]:
        if len(data) > settings.ASSET_MAX_BYTES:
            raise ValueError("size")
        if content_type not in IMAGE_TYPES and content_type not in OTHER_TYPES:
            raise ValueError("type")
        if not _magic_ok(content_type, data):
            raise ValueError("type")
        if content_type in IMAGE_TYPES:
            try:
                cleaned = _reencode_image(data, content_type)
            except Exception as exc:
                raise ValueError("type") from exc
            return "clean", cleaned, content_type
        return "clean", data, content_type


class ExternalInspector:
    """Placeholder for a scanner service. It does not call a vendor."""

    name = "external"

    def __init__(self) -> None:
        if not os_endpoint():
            raise ImproperlyConfigured("INSPECT_URL is required when INSPECT_BACKEND=external")

    def scan(self, data: bytes, content_type: str) -> tuple[str, bytes, str]:
        raise ImproperlyConfigured("external inspection is not configured")


def os_endpoint() -> str:
    import os

    return os.environ.get("INSPECT_URL", "").strip()


def inspector_from_settings():
    name = settings.INSPECT_BACKEND
    if name == "builtin":
        return BuiltinInspector()
    if name == "external":
        return ExternalInspector()
    raise ImproperlyConfigured("INSPECT_BACKEND must be builtin or external")
