"""Organization routes. Every handler checks the caller's membership on the server."""

from __future__ import annotations

from django.http import HttpResponse
from ninja import File, Schema
from ninja.files import UploadedFile

from apps.api.auth_api import guard
from apps.orgs.access import gate
from apps.orgs.models import AuditLog, Organization
from apps.orgs.services import (
    accept_invite,
    add_domain,
    add_folder,
    add_project,
    check_org_domain,
    create_org,
    describe,
    invite,
    lock_template,
    move_code,
    panel_for_host,
    save_brand,
    save_template,
    set_role,
    store_org_asset,
)
from apps.orgs.sso import public_config, save_config
from infrastructure.errors import error_response
from infrastructure.messages import locale_from_request

UPLOAD = File(...)


class NameIn(Schema):
    name: str


class InviteIn(Schema):
    email: str
    role: str


class AcceptIn(Schema):
    token: str
    password: str = ""


class RoleIn(Schema):
    email: str
    role: str


class FolderIn(Schema):
    name: str
    project: int


class MoveIn(Schema):
    folder: int


class TemplateIn(Schema):
    name: str
    style: dict | None = None
    locked: bool = False


class LockIn(Schema):
    locked: bool = True


class BrandIn(Schema):
    color: str = ""
    panelHost: str = ""
    logo: str = ""


class SsoConfigIn(Schema):
    kind: str
    issuer: str = ""
    clientId: str = ""
    metadataUrl: str = ""


class DomainIn(Schema):
    hostname: str
    whiteLabel: bool = False


def _member(request, org_id: int, minimum: str):
    user = guard(request)
    if isinstance(user, HttpResponse):
        return user, None
    org, problem = gate(user, org_id, minimum)
    if problem == "forbidden":
        return error_response(request, 403), None
    if problem or org is None:
        return error_response(request, 404), None
    return user, org


def register(api) -> None:
    @api.post("/orgs")
    def open_org(request, body: NameIn):
        user = guard(request)
        if isinstance(user, HttpResponse):
            return user
        created = create_org(user, body.name)
        if isinstance(created, str):
            return error_response(request, 422, fields={"name": created})
        return describe(user, created)

    @api.get("/orgs")
    def org_list(request):
        user = guard(request)
        if isinstance(user, HttpResponse):
            return user
        rows = Organization.objects.filter(memberships__user=user, memberships__status="active")
        return [describe(user, row) for row in rows.distinct()]

    @api.get("/orgs/{org_id}")
    def org_one(request, org_id: int):
        user, org = _member(request, org_id, "observer")
        if org is None:
            return user
        return describe(user, org)

    @api.post("/orgs/{org_id}/invites")
    def send_invite(request, org_id: int, body: InviteIn):
        user, org = _member(request, org_id, "admin")
        if org is None:
            return user
        result = invite(user, org, body.email, body.role, locale_from_request(request))
        if result != "ok":
            status = 403 if result == "forbidden" else 422
            return error_response(request, status, fields={"request": result})
        return {"ok": True}

    @api.post("/orgs/invites/accept")
    def take_invite(request, body: AcceptIn):
        result = accept_invite(body.token, body.password)
        if result != "ok":
            return error_response(request, 422, fields={result: "invalid"})
        return {"ok": True}

    @api.post("/orgs/{org_id}/roles")
    def change_role(request, org_id: int, body: RoleIn):
        user, org = _member(request, org_id, "admin")
        if org is None:
            return user
        result = set_role(user, org, body.email, body.role)
        if result != "ok":
            status = 403 if result == "forbidden" else 422
            return error_response(request, status, fields={"request": result})
        return {"ok": True}

    @api.post("/orgs/{org_id}/projects")
    def project(request, org_id: int, body: NameIn):
        user, org = _member(request, org_id, "member")
        if org is None:
            return user
        created = add_project(user, org, body.name)
        if isinstance(created, str):
            return error_response(request, 422, fields={"name": created})
        return {"id": created.pk, "name": created.name}

    @api.post("/orgs/{org_id}/folders")
    def folder(request, org_id: int, body: FolderIn):
        user, org = _member(request, org_id, "member")
        if org is None:
            return user
        created = add_folder(user, org, body.name, body.project)
        if isinstance(created, str):
            return error_response(request, 422, fields={"request": created})
        return {"id": created.pk, "name": created.name}

    @api.get("/orgs/{org_id}/audit")
    def audit(request, org_id: int):
        user, org = _member(request, org_id, "observer")
        if org is None:
            return user
        rows = AuditLog.objects.filter(organization=org).order_by("-created_at")[:100]
        return [
            {
                "action": row.action,
                "objectType": row.object_type,
                "objectId": row.object_id,
                "meta": row.meta,
                "at": row.created_at.isoformat(),
            }
            for row in rows
        ]

    @api.post("/orgs/{org_id}/templates")
    def template(request, org_id: int, body: TemplateIn):
        user, org = _member(request, org_id, "member")
        if org is None:
            return user
        result = save_template(user, org, body.name, body.style or {}, body.locked)
        if result != "ok":
            status = 403 if result == "forbidden" else 422
            return error_response(request, status, fields={"request": result})
        return {"ok": True}

    @api.post("/orgs/{org_id}/templates/{template_id}/lock")
    def template_lock(request, org_id: int, template_id: int, body: LockIn):
        user, org = _member(request, org_id, "admin")
        if org is None:
            return user
        result = lock_template(user, org, template_id, body.locked)
        if result != "ok":
            return error_response(request, 404)
        return {"ok": True}

    @api.post("/orgs/{org_id}/assets")
    def upload(request, org_id: int, file: UploadedFile = UPLOAD):
        user, org = _member(request, org_id, "member")
        if org is None:
            return user
        try:
            asset = store_org_asset(
                user, org, file.read(), file.content_type or "", file.name or ""
            )
        except ValueError as exc:
            reason = exc.args[0] if exc.args else "type"
            return error_response(request, 422, fields={"file": str(reason)})
        return {"id": str(asset.id), "status": asset.status}

    @api.get("/orgs/{org_id}/assets")
    def assets(request, org_id: int):
        from apps.codes.models import Asset

        user, org = _member(request, org_id, "observer")
        if org is None:
            return user
        rows = Asset.objects.filter(organization=org, status="clean")
        return [{"id": str(row.id), "kind": row.kind, "size": row.size} for row in rows]

    @api.post("/orgs/{org_id}/codes/{code_id}/move")
    def move(request, org_id: int, code_id: str, body: MoveIn):
        user, org = _member(request, org_id, "member")
        if org is None:
            return user
        result = move_code(user, org, code_id, body.folder)
        if result != "ok":
            status = 403 if result == "forbidden" else 404
            return error_response(request, status)
        return {"ok": True}

    @api.post("/orgs/{org_id}/branding")
    def branding(request, org_id: int, body: BrandIn):
        user, org = _member(request, org_id, "admin")
        if org is None:
            return user
        result = save_brand(user, org, body.color, body.panelHost, body.logo)
        if result == "plan":
            return error_response(
                request, 403, message_key="errors.plan_required", code="plan_required"
            )
        if result != "ok":
            return error_response(request, 422, fields={"request": result})
        return {"ok": True}

    @api.get("/cabinet/panel")
    def panel(request, host: str = ""):
        return panel_for_host(host)

    @api.post("/orgs/{org_id}/sso")
    def sso_config(request, org_id: int, body: SsoConfigIn):
        user, org = _member(request, org_id, "admin")
        if org is None:
            return user
        result = save_config(
            org,
            body.kind,
            {"issuer": body.issuer, "clientId": body.clientId, "metadataUrl": body.metadataUrl},
        )
        if result != "ok":
            return error_response(request, 422, fields={"kind": result})
        from apps.orgs.audit import record

        record(org, user, "sso.config", "organization", str(org.pk), {"kind": body.kind})
        return {"kind": org.sso_kind, "config": public_config(org)}

    @api.post("/orgs/{org_id}/domains")
    def domain(request, org_id: int, body: DomainIn):
        user, org = _member(request, org_id, "admin")
        if org is None:
            return user
        created = add_domain(user, org, body.hostname, body.whiteLabel)
        if isinstance(created, str):
            return error_response(request, 422, fields={"host": created})
        return {"id": created.pk, "hostname": created.hostname, "status": created.status}

    @api.post("/orgs/{org_id}/domains/{domain_id}/check")
    def domain_check(request, org_id: int, domain_id: int):
        user, org = _member(request, org_id, "admin")
        if org is None:
            return user
        result = check_org_domain(user, org, domain_id)
        if isinstance(result, str):
            status = 404 if result == "missing" else 200
            return error_response(request, status) if result == "missing" else {"status": result}
        return {"id": result.pk, "status": result.status}

    @api.get("/orgs/{org_id}/domains")
    def domains(request, org_id: int):
        from apps.redirect.models import CustomDomain

        user, org = _member(request, org_id, "observer")
        if org is None:
            return user
        rows = CustomDomain.objects.filter(organization=org).exclude(status="retired")
        return [{"id": row.pk, "hostname": row.hostname, "status": row.status} for row in rows]
