"""Object roles. The owner is stored on the code; grants add editor or viewer."""

from __future__ import annotations

from apps.codes.models import CodeGrant, QrCode

RANK = {"viewer": 1, "editor": 2, "owner": 3}


def role_for(user, code: QrCode) -> str | None:
    if user is None or not getattr(user, "is_authenticated", False):
        return None
    if code.owner_id == user.id:
        return "owner"
    grant = CodeGrant.objects.filter(code=code, user=user).first()
    if grant is None:
        return None
    return grant.role if grant.role in RANK else None


def allows(user, code: QrCode, minimum: str) -> bool:
    role = role_for(user, code)
    if role is None:
        return False
    return RANK[role] >= RANK[minimum]
