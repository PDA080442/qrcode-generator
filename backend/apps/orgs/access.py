"""Organization roles. Names are read from ORG_ROLES (A-3, provisional)."""

from __future__ import annotations

from django.conf import settings

from apps.orgs.models import Membership, Organization

RANK = {"observer": 1, "member": 2, "admin": 3, "owner": 4}
CODE_ROLE = {"observer": "viewer", "member": "editor", "admin": "owner", "owner": "owner"}


def configured_roles() -> tuple[str, ...]:
    raw = settings.ORG_ROLES or "owner,admin,member,observer"
    found = tuple(part.strip() for part in raw.split(",") if part.strip())
    return found or ("owner", "admin", "member", "observer")


def rank_of(role: str) -> int:
    if role not in configured_roles():
        return 0
    return RANK.get(role, 0)


def active(user, organization) -> Membership | None:
    if user is None or not getattr(user, "is_authenticated", False):
        return None
    return Membership.objects.filter(organization=organization, user=user, status="active").first()


def gate(user, org_id: int, minimum: str) -> tuple[Organization | None, str]:
    org = Organization.objects.filter(pk=org_id).first()
    if org is None:
        return None, "missing"
    row = active(user, org)
    if row is None:
        return None, "missing"
    if rank_of(row.role) < rank_of(minimum):
        return org, "forbidden"
    return org, ""


def org_code_role(user, organization_id: int | None) -> str | None:
    if organization_id is None:
        return None
    row = Membership.objects.filter(
        organization_id=organization_id, user=user, status="active"
    ).first()
    if row is None:
        return None
    return CODE_ROLE.get(row.role)


def folder_access(user, folder_id: int):
    from apps.codes.models import Folder

    folder = Folder.objects.filter(pk=folder_id).first()
    if folder is None:
        return "missing", None
    if folder.organization_id is None:
        if folder.owner_id != user.id:
            return "missing", None
        return "ok", folder
    _org, problem = gate(user, folder.organization_id, "member")
    if problem == "forbidden":
        return "forbidden", None
    if problem:
        return "missing", None
    return "ok", folder


def style_locked(user, code) -> bool:
    from apps.codes.models import DesignTemplate

    if not code.organization_id:
        return False
    row = active(user, code.organization)
    if row is not None and rank_of(row.role) >= rank_of("admin"):
        return False
    return DesignTemplate.objects.filter(organization_id=code.organization_id, locked=True).exists()
