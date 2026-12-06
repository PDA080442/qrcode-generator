"""TXT lookup for domain proof. Tests inject the result; CI does not query the network."""

from __future__ import annotations

import socket
import struct

from django.conf import settings

_txt = None


def set_txt(fn) -> None:
    global _txt
    _txt = fn


def reset_txt() -> None:
    global _txt
    _txt = None


def lookup_txt(name: str) -> list[str]:
    if _txt is not None:
        return list(_txt(name))
    if settings.DJANGO_ENV == "test":
        return []
    server = _nameserver()
    if not server:
        return []
    try:
        return _query(server, name)
    except OSError:
        return []


def _nameserver() -> str:
    try:
        text = open("/etc/resolv.conf", encoding="utf-8").read()
    except OSError:
        return ""
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0] == "nameserver":
            return parts[1]
    return ""


def _encode_name(name: str) -> bytes:
    body = b""
    for label in name.rstrip(".").split("."):
        raw = label.encode("idna")
        body += bytes([len(raw)]) + raw
    return body + b"\x00"


def _query(server: str, name: str) -> list[str]:
    packet = struct.pack("!HHHHHH", 1, 0x0100, 1, 0, 0, 0) + _encode_name(name)
    packet += struct.pack("!HH", 16, 1)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(2)
    try:
        sock.sendto(packet, (server, 53))
        data, _addr = sock.recvfrom(2048)
    finally:
        sock.close()
    return _parse(data)


def _skip_name(data: bytes, index: int) -> int:
    while index < len(data):
        length = data[index]
        if length == 0:
            return index + 1
        if length >= 192:
            return index + 2
        index += 1 + length
    return index


def _parse(data: bytes) -> list[str]:
    if len(data) < 12:
        return []
    count = struct.unpack("!H", data[6:8])[0]
    index = _skip_name(data, 12)
    index += 4
    found: list[str] = []
    for _item in range(count):
        index = _skip_name(data, index)
        if index + 10 > len(data):
            break
        rtype, _cls, _ttl, size = struct.unpack("!HHIH", data[index : index + 10])
        index += 10
        chunk = data[index : index + size]
        index += size
        if rtype != 16:
            continue
        cursor = 0
        parts: list[bytes] = []
        while cursor < len(chunk):
            take = chunk[cursor]
            cursor += 1
            parts.append(chunk[cursor : cursor + take])
            cursor += take
        found.append(b"".join(parts).decode("utf-8", "replace"))
    return found
