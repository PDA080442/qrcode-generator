"""Basic contrast and logo-area warnings. The full laboratory is a later phase."""

from __future__ import annotations

from apps.codes.provisional import load_provisional


def _channel(hex_color: str, index: int) -> float:
    value = int(hex_color[1 + index * 2 : 3 + index * 2], 16) / 255
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def contrast_ratio(foreground: str, background: str) -> float:
    def lum(color: str) -> float:
        r, g, b = (_channel(color, i) for i in range(3))
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    left, right = lum(foreground), lum(background)
    lighter, darker = max(left, right), min(left, right)
    return (lighter + 0.05) / (darker + 0.05)


def review(style: dict) -> list[str]:
    cfg = load_provisional()
    warnings: list[str] = []
    foreground = style.get("foreground", "#000000")
    background = style.get("background", "#ffffff")
    if contrast_ratio(foreground, background) < float(cfg["contrastWarn"]):
        warnings.append("contrast")
    end = style.get("gradientTo")
    if end and contrast_ratio(end, background) < float(cfg["contrastWarn"]):
        warnings.append("gradient")
    scale = float(style.get("logoScale") or 0)
    if scale > 0 and scale * scale > float(cfg["logoWarnRatio"]):
        warnings.append("logo")
    return warnings
