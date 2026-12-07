"""Scan score. The same formula runs in the browser. It is not a camera guarantee.

Manual scans can later set labScale and labOffset. Until then both are identity.
"""

from __future__ import annotations

import math

from apps.codes.checks import contrast_ratio
from apps.codes.provisional import load_provisional

PRINT_FORMATS = frozenset({"pdf", "eps", "zip"})
_ECC_SCORE = {"L": 60, "M": 80, "Q": 90, "H": 100}


def _rint(value: float) -> int:
    return int(math.floor(value + 0.5))


def _luminance(color: str) -> float:
    def channel(index: int) -> float:
        value = int(color[1 + index * 2 : 3 + index * 2], 16) / 255
        if value <= 0.04045:
            return value / 12.92
        return ((value + 0.055) / 1.055) ** 2.4

    red, green, blue = (channel(index) for index in range(3))
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _number(raw: dict, key: str, default: float, low: float, high: float) -> float:
    try:
        value = float(raw.get(key, default))
    except (TypeError, ValueError):
        value = default
    if value < low:
        return low
    if value > high:
        return high
    return value


def print_view(raw: dict | None) -> dict:
    cfg = load_provisional()
    source = raw or {}
    return {
        "distanceMm": _number(source, "distanceMm", float(cfg["defaultDistanceMm"]), 50, 5000),
        "sideMm": _number(source, "sideMm", float(cfg["defaultPrintSideMm"]), 5, 500),
    }


def recommended_side_mm(distance_mm: float) -> float:
    cfg = load_provisional()
    return max(float(cfg["cardMinSideMm"]), distance_mm * float(cfg["distanceFactor"]))


def export_pixels(side_mm: float, dpi: int | None = None) -> int:
    cfg = load_provisional()
    used = int(dpi or cfg["printDpi"])
    raw = _rint(side_mm / 25.4 * used)
    return min(2048, max(128, raw))


def assess(matrix: dict, style: dict, print_spec: dict | None = None) -> dict:
    cfg = load_provisional()
    spec = print_view(print_spec)
    foreground = str(style.get("foreground") or "#000000")
    if style.get("transparent"):
        background = "#ffffff"
    else:
        background = str(style.get("background") or "#ffffff")
    ratio = contrast_ratio(foreground, background)
    gradient = style.get("gradientTo")
    gradient_ratio = contrast_ratio(str(gradient), background) if gradient else None
    worst = ratio if gradient_ratio is None else min(ratio, gradient_ratio)
    target = float(cfg["contrastTarget"])
    contrast_factor = min(100, _rint(min(worst, target) / target * 100)) if target else 0
    area = float(style.get("logoScale") or 0) ** 2
    ceiling = float(cfg["logoScoreCeiling"])
    logo_factor = 0 if ceiling <= 0 else min(100, _rint(max(0.0, 1 - area / ceiling) * 100))
    recommended = recommended_side_mm(spec["distanceMm"])
    module_factor = 0 if recommended <= 0 else min(100, _rint(spec["sideMm"] / recommended * 100))
    quiet = int(matrix["quiet"])
    quiet_factor = 100 if quiet >= int(cfg["quietModules"]) else 0
    ecc = str(matrix["ecc"])
    version = int(matrix["version"])
    used = int(matrix["usedBits"])
    capacity = max(1, int(matrix["capacityBits"]))
    fill = used / capacity
    comfort = float(cfg["fillComfort"])
    if fill <= comfort:
        fill_score = 100
    else:
        span = max(0.0001, 1 - comfort)
        fill_score = max(0, _rint(100 - (fill - comfort) / span * 100))
    version_score = max(0, 100 - max(0, version - int(cfg["versionComfort"])) * 8)
    capacity_factor = min(_ECC_SCORE.get(ecc, 60), version_score, fill_score)
    weights = cfg["labWeights"]
    weighted = (
        contrast_factor * int(weights["contrast"])
        + logo_factor * int(weights["logo"])
        + module_factor * int(weights["module"])
        + quiet_factor * int(weights["quiet"])
        + capacity_factor * int(weights["capacity"])
    )
    names = ("contrast", "logo", "module", "quiet", "capacity")
    total_weight = sum(int(weights[name]) for name in names)
    raw = weighted / total_weight
    adjusted = raw * float(cfg["labScale"]) + float(cfg["labOffset"])
    score = min(100, max(0, _rint(adjusted)))
    reasons: list[str] = []
    if _luminance(foreground) > _luminance(background):
        reasons.append("inversion")
    if ratio < float(cfg["contrastWarn"]):
        reasons.append("contrast")
    if gradient_ratio is not None and gradient_ratio < float(cfg["contrastWarn"]):
        reasons.append("gradient")
    if area > float(cfg["logoWarnRatio"]):
        reasons.append("logo")
    if spec["sideMm"] + 1e-9 < recommended:
        reasons.append("module")
    if quiet < int(cfg["quietModules"]):
        reasons.append("quiet")
    if version > int(cfg["heavyVersion"]):
        reasons.append("version")
    if fill > comfort:
        reasons.append("fill")
    if ecc == "L":
        reasons.append("ecc")
    hard = {"inversion", "contrast", "gradient"}
    print_allowed = not any(code in hard for code in reasons)
    reaction = str(cfg["reaction"])
    if reaction == "warn":
        download_allowed = True
    else:
        download_allowed = score >= int(cfg["passScore"]) and not reasons
    if reaction == "block":
        print_allowed = print_allowed and download_allowed
    blocking = hard | {"quiet"}
    passed = score >= int(cfg["passScore"]) and not any(code in blocking for code in reasons)
    module_mm = spec["sideMm"] / max(1, int(matrix["size"]))
    return {
        "score": score,
        "passed": passed,
        "printAllowed": print_allowed,
        "downloadAllowed": download_allowed,
        "reasons": reasons,
        "factors": {
            "contrast": contrast_factor,
            "logo": logo_factor,
            "module": module_factor,
            "quiet": quiet_factor,
            "capacity": capacity_factor,
        },
        "contrast": _rint(worst * 100) / 100,
        "logoArea": _rint(area * 1000) / 1000,
        "moduleMm": _rint(module_mm * 100) / 100,
        "recommendedSideMm": _rint(recommended * 10) / 10,
        "quiet": quiet,
        "version": version,
        "ecc": ecc,
        "fill": _rint(fill * 100) / 100,
        "pixels": export_pixels(spec["sideMm"]),
        "pixelsCapped": _rint(spec["sideMm"] / 25.4 * int(cfg["printDpi"])) > 2048,
    }
