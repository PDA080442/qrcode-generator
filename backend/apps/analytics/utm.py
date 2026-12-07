"""Campaign presets. No third-party identifier is invented or attached."""

from __future__ import annotations


def metrika_preset(campaign: str, content: str, medium: str = "qr") -> dict[str, str]:
    chosen = medium if medium in {"qr", "qrcode"} else "qr"
    return {
        "utm_medium": chosen,
        "utm_campaign": (campaign or "")[:80],
        "utm_content": (content or "")[:80],
    }
