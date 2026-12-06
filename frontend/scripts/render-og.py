#!/usr/bin/env python3
"""Draw the blueprint OG image. No product name and no scannable matrix."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

WIDTH = 1200
HEIGHT = 630
BG = (14, 59, 102)
LINE = (191, 224, 255)
MARK = (255, 210, 63)


def png(path: Path) -> None:
    raw = bytearray()
    for y in range(HEIGHT):
        raw.append(0)
        for x in range(WIDTH):
            raw.extend(pixel(x, y))
    payload = zlib.compress(bytes(raw), 9)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    header = struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 2, 0, 0, 0)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", payload)
        + chunk(b"IEND", b"")
    )


def pixel(x: int, y: int) -> tuple[int, int, int]:
    margin = 36
    if x < margin or y < margin or x >= WIDTH - margin or y >= HEIGHT - margin:
        return BG
    edge = (
        x < margin + 3
        or y < margin + 3
        or x >= WIDTH - margin - 3
        or y >= HEIGHT - margin - 3
    )
    corner = (x < margin + 48 or x >= WIDTH - margin - 48) and (
        y < margin + 48 or y >= HEIGHT - margin - 48
    )
    if edge or (corner and (x % 8 < 3 or y % 8 < 3)):
        return LINE
    if abs(y - HEIGHT // 2) < 2 and margin + 80 < x < WIDTH - 220:
        return LINE
    if abs(x - 160) < 2 and 120 < y < HEIGHT - 120:
        return LINE
    if (
        WIDTH - 280 < x < WIDTH - margin - 16
        and HEIGHT - 160 < y < HEIGHT - margin - 16
    ):
        if x < WIDTH - 274 or y < HEIGHT - 154:
            return MARK
        return BG
    return BG


if __name__ == "__main__":
    target = Path(__file__).resolve().parents[2] / "backend" / "static" / "og.png"
    png(target)
