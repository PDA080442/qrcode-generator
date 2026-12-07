"""QR matrix. The module grid is the only source of truth for later drawing."""

from __future__ import annotations

import hashlib

from apps.codes.provisional import load_provisional
from apps.codes.vendor.qrcodegen import QrCode, QrSegment

ECC = {
    "L": QrCode.Ecc.LOW,
    "M": QrCode.Ecc.MEDIUM,
    "Q": QrCode.Ecc.QUARTILE,
    "H": QrCode.Ecc.HIGH,
}


def encode_matrix(text: str, ecc: str | None = None, *, logo: bool = False) -> dict:
    if not isinstance(text, str) or text == "":
        raise ValueError("empty")
    cfg = load_provisional()
    level = cfg["eccWhenLogo"] if logo else (ecc or cfg["defaultEcc"])
    if level not in ECC:
        raise ValueError("ecc")
    quiet = int(cfg["quietModules"])
    if quiet < 4:
        raise ValueError("quiet")
    ecl = ECC[level]
    segments = QrSegment.make_segments(text)
    symbol = QrCode.encode_segments(segments, ecl, boostecl=False)
    version = symbol.get_version()
    side = symbol.get_size()
    full = side + quiet * 2
    modules = [
        [1 if symbol.get_module(x - quiet, y - quiet) else 0 for x in range(full)]
        for y in range(full)
    ]
    used = QrSegment.get_total_bits(segments, version) or 0
    capacity = QrCode._get_num_data_codewords(version, symbol.get_error_correction_level()) * 8
    return {
        "version": version,
        "ecc": level,
        "mask": symbol.get_mask(),
        "quiet": quiet,
        "symbolSize": side,
        "size": full,
        "modules": modules,
        "usedBits": used,
        "capacityBits": capacity,
    }


def matrix_fingerprint(matrix: dict) -> str:
    bits = "".join("".join(str(cell) for cell in row) for row in matrix["modules"])
    return hashlib.sha256(bits.encode("ascii")).hexdigest()
