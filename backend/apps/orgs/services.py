"""Team workflow: invites, projects, assets, branding, and org domains."""

from __future__ import annotations

import hashlib
import secrets

from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.services import check_password_rules
from apps.orgs.access import configured_roles, gate, rank_of
from apps.orgs.audit import record
from apps.orgs.models import Membership, Organization, Project
from infrastructure.mailer import send_token_mail


def _hash(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def create_org(user, name: str) -> Organization | str:
    cleaned = name.strip()
    if not cleaned or len(cleaned) > 80:
        return "name"
    org = Organization.objects.create(name=cleaned)
    Membership.objects.create(
        organization=org, user=user, email=user.email.lower(), role="owner", status="active"
    )
    record(org, user, "org.create", "organization", str(org.pk), {})
    return org


def invite(actor, org: Organization, email: str, role: str, locale: str) -> str:
    allowed = [name for name in configured_roles() if name != "owner"]
    if role not in allowed:
        return "role"
    actor_row = Membership.objects.filter(organization=org, user=actor, status="active").first()
    if actor_row is None or rank_of(actor_row.role) < rank_of("admin"):
        return "forbidden"
    if rank_of(actor_row.role) <= rank_of(role):
        return "role"
    address = email.strip().lower()
    if "@" not in address or len(address) > 200:
        return "email"
    existing = Membership.objects.filter(organization=org, email=address, status="active").first()
    if existing is not None:
        return "email"
    raw = secrets.token_urlsafe(24)
    row, _created = Membership.objects.update_or_create(
        organization=org,
        email=address,
        defaults={
            "role": role,
            "status": "invited",
            "token_hash": _hash(raw),
            "user": User.objects.filter(email__iexact=address).exclude(status="deleted").first(),
        },
    )
    send_token_mail(locale, "orgInvite", address, raw)
    record(org, actor, "member.invite", "membership", str(row.pk), {"role": role})
    return "ok"


def accept_invite(raw: str, password: str) -> str:
    row = Membership.objects.filter(token_hash=_hash(raw), status="invited").first()
    if row is None:
        return "token"
    user = User.objects.filter(email__iexact=row.email).exclude(status="deleted").first()
    if user is None:
        if not check_password_rules(password):
            return "password"
        user = User.objects.create_user(
            row.email,
            password,
            status="active",
            is_active=True,
            email_verified_at=timezone.now(),
        )
    row.user = user
    row.status = "active"
    row.token_hash = ""
    row.save(update_fields=["user", "status", "token_hash"])
    record(row.organization, user, "member.join", "membership", str(row.pk), {"role": row.role})
    return "ok"


def set_role(actor, org: Organization, email: str, role: str) -> str:
    actor_row = Membership.objects.filter(organization=org, user=actor, status="active").first()
    if actor_row is None or rank_of(actor_row.role) < rank_of("admin"):
        return "forbidden"
    if role not in configured_roles() or role == "owner":
        return "role"
    if rank_of(actor_row.role) <= rank_of(role):
        return "role"
    target = Membership.objects.filter(organization=org, email=email.strip().lower()).first()
    if target is None or target.role == "owner" or target.user_id == actor.id:
        return "member"
    if rank_of(actor_row.role) <= rank_of(target.role):
        return "role"
    target.role = role
    target.save(update_fields=["role"])
    record(org, actor, "member.role", "membership", str(target.pk), {"role": role})
    return "ok"


def add_project(user, org: Organization, name: str) -> Project | str:
    cleaned = name.strip()
    if not cleaned or len(cleaned) > 80:
        return "name"
    project = Project.objects.create(organization=org, name=cleaned)
    record(org, user, "project.create", "project", str(project.pk), {})
    return project


def add_folder(user, org: Organization, name: str, project_id: int):
    from apps.codes.models import Folder

    project = Project.objects.filter(organization=org, pk=project_id).first()
    cleaned = name.strip()
    if project is None or not cleaned or len(cleaned) > 80:
        return "fields"
    folder = Folder.objects.create(owner=user, name=cleaned, organization=org, project=project)
    record(org, user, "folder.create", "folder", str(folder.pk), {"project": project.pk})
    return folder


def move_code(user, destination_org: Organization, code_id: str, folder_id: int) -> str:
    from apps.codes.models import Folder, QrCode

    code = QrCode.objects.filter(pk=code_id).first()
    folder = Folder.objects.filter(pk=folder_id, organization=destination_org).first()
    if code is None or folder is None:
        return "missing"
    source_id = code.organization_id
    if source_id is None:
        if code.owner_id != user.id:
            return "forbidden"
    elif source_id == destination_org.id:
        _org, problem = gate(user, source_id, "member")
        if problem:
            return "forbidden"
    else:
        _source, source_problem = gate(user, source_id, "owner")
        _dest, dest_problem = gate(user, destination_org.id, "owner")
        if source_problem or dest_problem:
            return "forbidden"
    code.folder = folder
    code.organization = destination_org
    code.save(update_fields=["folder", "organization"])
    record(
        destination_org,
        user,
        "code.move",
        "code",
        str(code.id),
        {"folder": folder.pk, "project": folder.project_id or 0},
    )
    return "ok"


def save_template(user, org: Organization, name: str, style, locked: bool) -> str:
    from apps.codes.cabinet import _style_ok
    from apps.codes.models import DesignTemplate

    cleaned = name.strip()
    if not cleaned or len(cleaned) > 80 or not _style_ok(style or {}):
        return "fields"
    if locked:
        _org, problem = gate(user, org.id, "admin")
        if problem:
            return "forbidden"
    DesignTemplate.objects.create(
        owner=user, name=cleaned, style=style or {}, organization=org, locked=bool(locked)
    )
    record(org, user, "template.save", "template", cleaned, {"locked": bool(locked)})
    return "ok"


def lock_template(user, org: Organization, template_id: int, locked: bool) -> str:
    from apps.codes.models import DesignTemplate

    row = DesignTemplate.objects.filter(organization=org, pk=template_id).first()
    if row is None:
        return "missing"
    row.locked = bool(locked)
    row.save(update_fields=["locked"])
    record(org, user, "template.lock", "template", str(row.pk), {"locked": bool(locked)})
    return "ok"


def store_org_asset(user, org: Organization, data: bytes, content_type: str, original: str):
    from apps.codes.uploads import store_upload

    asset = store_upload(user, data, content_type, original)
    if asset.organization_id is None:
        asset.organization = org
        asset.save(update_fields=["organization"])
    record(org, user, "asset.add", "asset", str(asset.id), {"kind": asset.kind})
    return asset


def branding_allowed(org: Organization) -> bool:
    from django.conf import settings

    allowed = {part.strip() for part in settings.WHITE_LABEL_PLANS.split(",") if part.strip()}
    return bool(org.plan) and org.plan in allowed


def save_brand(user, org: Organization, color: str, panel_host: str, logo: str) -> str:
    from apps.codes.models import Asset
    from apps.redirect.service import check_hostname

    if not branding_allowed(org):
        return "plan"
    host = ""
    if panel_host.strip():
        host = check_hostname(panel_host)
        if not host:
            return "host"
    logo_id = ""
    if logo:
        asset = Asset.objects.filter(pk=logo, organization=org, status="clean").first()
        if asset is None:
            return "logo"
        logo_id = str(asset.id)
    org.branding = {"color": color.strip()[:32], "logo": logo_id}
    org.panel_host = host
    org.save(update_fields=["branding", "panel_host"])
    record(org, user, "brand.save", "organization", str(org.pk), {"host": host})
    return "ok"


def panel_for_host(host: str) -> dict:
    from apps.redirect.service import check_hostname

    name = check_hostname(host)
    if not name:
        return {"enabled": False}
    org = Organization.objects.filter(panel_host=name).first()
    if org is None or not branding_allowed(org):
        return {"enabled": False}
    branding = org.branding if isinstance(org.branding, dict) else {}
    return {"enabled": True, "color": str(branding.get("color", ""))[:32]}


def add_domain(user, org: Organization, hostname: str, white_label: bool):
    from apps.redirect.models import CustomDomain
    from apps.redirect.service import check_hostname

    name = check_hostname(hostname)
    if not name or CustomDomain.objects.filter(hostname=name).exists():
        return "host"
    row = CustomDomain.objects.create(
        owner=user,
        organization=org,
        hostname=name,
        token=secrets.token_urlsafe(18),
        white_label=bool(white_label),
        status="pending",
        tls_mode="edge",
    )
    record(org, user, "domain.add", "domain", str(row.pk), {"host": name})
    return row


def check_org_domain(user, org: Organization, domain_id: int):
    from apps.redirect.dns import lookup_txt
    from apps.redirect.models import CustomDomain

    row = (
        CustomDomain.objects.filter(organization=org, pk=domain_id)
        .exclude(status="retired")
        .first()
    )
    if row is None:
        return "missing"
    proof = f"qr-verify={row.token}"
    if proof not in lookup_txt(f"_qr-verify.{row.hostname}"):
        return "pending"
    row.status = "verified"
    row.save(update_fields=["status"])
    record(org, user, "domain.verify", "domain", str(row.pk), {"host": row.hostname})
    return row


def describe(user, org: Organization) -> dict:
    from apps.codes.models import Folder

    row = Membership.objects.filter(organization=org, user=user, status="active").first()
    projects = [{"id": item.pk, "name": item.name} for item in org.projects.all()]
    folders = [
        {"id": item.pk, "name": item.name, "project": item.project_id}
        for item in Folder.objects.filter(organization=org)
    ]
    members = [
        {"email": item.email, "role": item.role, "status": item.status}
        for item in org.memberships.all().order_by("email")
    ]
    return {
        "id": org.pk,
        "name": org.name,
        "role": row.role if row else "",
        "plan": org.plan,
        "brandingEnabled": branding_allowed(org),
        "ssoKind": org.sso_kind,
        "projects": projects,
        "folders": folders,
        "members": members,
    }
