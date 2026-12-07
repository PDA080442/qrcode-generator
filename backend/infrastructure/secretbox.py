"""Encrypt a short secret with the standard library.

The key is TOTP_KEY, or the Django secret when that variable is empty.
This is a stand-in until a key manager is chosen. The ciphertext is
HMAC-SHA256 in counter mode, then a second HMAC over the ciphertext.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets

from django.conf import settings


def _key() -> bytes:
    material = settings.TOTP_KEY or settings.SECRET_KEY
    return hashlib.sha256(material.encode()).digest()


def _stream(key: bytes, nonce: bytes, length: int) -> bytes:
    blocks = []
    counter = 0
    while sum(len(block) for block in blocks) < length:
        blocks.append(hmac.new(key, nonce + counter.to_bytes(4, "big"), hashlib.sha256).digest())
        counter += 1
    return b"".join(blocks)[:length]


def seal(plain: str) -> str:
    key = _key()
    nonce = secrets.token_bytes(16)
    data = plain.encode()
    cipher = bytes(
        left ^ right for left, right in zip(data, _stream(key, nonce, len(data)), strict=True)
    )
    mac = hmac.new(key, b"mac" + nonce + cipher, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(nonce + mac + cipher).decode()


def open_box(token: str) -> str:
    raw = base64.urlsafe_b64decode(token.encode())
    if len(raw) < 48:
        raise ValueError("seal")
    nonce, mac, cipher = raw[:16], raw[16:48], raw[48:]
    key = _key()
    expected = hmac.new(key, b"mac" + nonce + cipher, hashlib.sha256).digest()
    if not hmac.compare_digest(mac, expected):
        raise ValueError("seal")
    data = bytes(
        left ^ right for left, right in zip(cipher, _stream(key, nonce, len(cipher)), strict=True)
    )
    return data.decode()
