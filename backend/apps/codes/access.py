"""Object roles. The owner is stored on the code; grants add editor or viewer."""

from __future__ import annotations

from apps.codes.models import CodeGrant, QrCode

RANK = {"viewer": 1, "editor": 2, "owner": 3}


def _best(left: str | None, right: str | None) -> str | None:
    if left is None:
        return right
    if right is None:
        return left
    return left if RANK[left] >= RANK[right] else right


def role_for(user, code: QrCode) -> str | None:
    if user is None or not getattr(user, "is_authenticated", False):
        return None
    direct = "owner" if code.owner_id == user.id else None
    if direct is None:
        grant = CodeGrant.objects.filter(code=code, user=user).first()
        if grant is not None and grant.role in RANK:
            direct = grant.role
    from apps.orgs.access import org_code_role

    shared = org_code_role(user, code.organization_id)
    return _best(direct, shared)


def allows(user, code: QrCode, minimum: str) -> bool:
    role = role_for(user, code)
    if role is None:
        return False
    return RANK[role] >= RANK[minimum]
