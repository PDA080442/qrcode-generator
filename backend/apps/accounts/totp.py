"""TOTP (RFC 6238) and one-time recovery codes. The secret is stored sealed."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import time

from django.core import signing

from apps.accounts.models import RecoveryCode, User
from infrastructure.secretbox import open_box, seal

STEP = 30
DIGITS = 6
TICKET_SALT = "qr-mfa"
TICKET_MAX_AGE = 300
RECOVERY_COUNT = 8


def random_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _raw(secret: str) -> bytes:
    padded = secret.upper() + ("=" * ((8 - len(secret) % 8) % 8))
    return base64.b32decode(padded, casefold=True)


def code_at(secret: str, moment: int) -> str:
    counter = int(moment) // STEP
    digest = hmac.new(_raw(secret), struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 15
    binary = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return f"{binary % 10**DIGITS:0{DIGITS}d}"


def matches(secret: str, given: str, moment: int | None = None) -> bool:
    digits = "".join(ch for ch in given if ch.isdigit())
    if len(digits) != DIGITS:
        return False
    now = int(time.time()) if moment is None else int(moment)
    for shift in (-1, 0, 1):
        if hmac.compare_digest(digits, code_at(secret, now + shift * STEP)):
            return True
    return False


def stored_secret(user: User) -> str:
    if not user.totp_secret:
        return ""
    return open_box(user.totp_secret)


def begin_setup(user: User) -> str:
    secret = random_secret()
    user.totp_secret = seal(secret)
    user.totp_enabled = False
    user.save(update_fields=["totp_secret", "totp_enabled"])
    return secret


def _recovery_codes(user: User) -> list[str]:
    RecoveryCode.objects.filter(user=user).delete()
    shown = []
    rows = []
    for _index in range(RECOVERY_COUNT):
        code = secrets.token_hex(4)
        shown.append(code)
        rows.append(RecoveryCode(user=user, code_hash=hashlib.sha256(code.encode()).hexdigest()))
    RecoveryCode.objects.bulk_create(rows)
    return shown


def confirm_setup(user: User, code: str) -> list[str] | None:
    secret = stored_secret(user)
    if not secret or not matches(secret, code):
        return None
    user.totp_enabled = True
    user.save(update_fields=["totp_enabled"])
    return _recovery_codes(user)


def disable(user: User, code: str) -> bool:
    if not user.totp_enabled or not _accept(user, code):
        return False
    user.totp_enabled = False
    user.totp_secret = ""
    user.save(update_fields=["totp_enabled", "totp_secret"])
    RecoveryCode.objects.filter(user=user).delete()
    return True


def _recovery(user: User, code: str) -> bool:
    digest = hashlib.sha256(code.strip().lower().encode()).hexdigest()
    row = RecoveryCode.objects.filter(user=user, code_hash=digest, used_at__isnull=True).first()
    if row is None:
        return False
    from django.utils import timezone

    row.used_at = timezone.now()
    row.save(update_fields=["used_at"])
    return True


def _accept(user: User, code: str) -> bool:
    secret = stored_secret(user)
    if secret and matches(secret, code):
        return True
    return _recovery(user, code)


def issue_ticket(user: User) -> str:
    return signing.dumps({"uid": user.id}, salt=TICKET_SALT)


def user_from_ticket(ticket: str) -> User | None:
    try:
        payload = signing.loads(ticket, salt=TICKET_SALT, max_age=TICKET_MAX_AGE)
    except signing.BadSignature:
        return None
    return User.objects.filter(pk=payload.get("uid"), status="active", is_active=True).first()


def consume_second_factor(ticket: str, code: str) -> User | None:
    user = user_from_ticket(ticket)
    if user is None or not user.totp_enabled:
        return None
    if not _accept(user, code):
        return None
    return user
