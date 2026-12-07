"""Dynamic codes, short links, landings, and domains. Signup stays closed."""

from __future__ import annotations

from django.http import HttpResponse
from ninja import Schema

from apps.api.auth_api import actor, guard
from apps.codes.access import allows
from apps.codes.cabinet import detail
from apps.codes.models import QrCode
from apps.redirect.models import CustomDomain, LandingPage, ShortLink
from apps.redirect.service import (
    block_host,
    change_destination,
    check_domain,
    create_domain,
    create_landing,
    create_short,
    preview_target,
    publish_landing,
)
from infrastructure.errors import error_response


class LinkIn(Schema):
    slug: str
    url: str
    utm: dict | None = None
    password: str = ""
    rules: list | None = None
    expiresAt: str = ""


class LandingIn(Schema):
    title: str
    kind: str
    slug: str
    blocks: list | None = None


class PublishIn(Schema):
    mode: str
    domain: int | None = None


class DomainIn(Schema):
    hostname: str
    whiteLabel: bool = False


class HostIn(Schema):
    host: str


class DestinationIn(Schema):
    url: str | None = None
    status: str | None = None
    password: str | None = None
    expiresAt: str | None = None
    rules: list | None = None


def _user(request):
    found = guard(request)
    if isinstance(found, HttpResponse):
        return found
    return found


def register(api) -> None:
    @api.post("/codes/{code_id}/destination")
    def edit_destination(request, code_id: str, body: DestinationIn):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        code = QrCode.objects.filter(pk=code_id).first()
        if code is None or not allows(user, code, "viewer"):
            return error_response(request, 404)
        result = change_destination(user, code, body.model_dump(exclude_unset=True))
        if result != "ok":
            status = 403 if result == "forbidden" else 422
            return error_response(request, status, fields={"request": result})
        code.refresh_from_db()
        return detail(user, code)

    @api.get("/codes/{code_id}/scan-preview")
    def scan_preview(request, code_id: str, ua: str = "", lang: str = ""):
        user = actor(request)
        if user is None:
            return error_response(request, 401)
        code = QrCode.objects.filter(pk=code_id).first()
        if code is None or not allows(user, code, "viewer"):
            return error_response(request, 404)
        return preview_target(code, ua, lang[:8], "")

    @api.post("/links")
    def add_link(request, body: LinkIn):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        created = create_short(
            user, body.slug, body.url, body.utm, body.password, body.rules, body.expiresAt
        )
        if isinstance(created, str):
            return error_response(request, 422, fields={"request": created})
        return {"slug": created.slug, "status": created.status}

    @api.get("/links")
    def links(request):
        user = actor(request)
        if user is None:
            return error_response(request, 401)
        rows = ShortLink.objects.filter(owner=user).order_by("-created_at")[:200]
        return [{"slug": row.slug, "status": row.status, "clicks": row.click_count} for row in rows]

    @api.post("/landings")
    def add_landing(request, body: LandingIn):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        created = create_landing(user, body.title, body.kind, body.slug, body.blocks)
        if isinstance(created, str):
            return error_response(request, 422, fields={"request": created})
        return {"id": created.pk, "slug": created.slug, "status": created.status}

    @api.post("/landings/{landing_id}/publish")
    def publish(request, landing_id: int, body: PublishIn):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        result = publish_landing(user, landing_id, body.mode, body.domain)
        if isinstance(result, str):
            return error_response(request, 422, fields={"request": result})
        return {"id": result.pk, "status": result.status, "publish": result.publish}

    @api.get("/landings")
    def landings(request):
        user = actor(request)
        if user is None:
            return error_response(request, 401)
        rows = LandingPage.objects.filter(owner=user).order_by("-created_at")[:200]
        return [
            {
                "id": row.pk,
                "slug": row.slug,
                "kind": row.kind,
                "status": row.status,
                "noindex": True,
            }
            for row in rows
        ]

    @api.post("/domains")
    def add_domain(request, body: DomainIn):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        created = create_domain(user, body.hostname, body.whiteLabel)
        if isinstance(created, str):
            return error_response(request, 422, fields={"request": created})
        return {
            "id": created.pk,
            "hostname": created.hostname,
            "status": created.status,
            "record": f"qr-verify={created.token}",
            "name": f"_qr-verify.{created.hostname}",
            "tls": created.tls_mode,
        }

    @api.post("/domains/{domain_id}/check")
    def verify_domain(request, domain_id: int):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        result = check_domain(user, domain_id)
        if isinstance(result, str):
            status = 404 if result == "missing" else 422
            return error_response(request, status, fields={"request": result})
        return {"id": result.pk, "status": result.status, "tls": result.tls_mode}

    @api.get("/domains")
    def domains(request):
        user = actor(request)
        if user is None:
            return error_response(request, 401)
        rows = CustomDomain.objects.filter(owner=user).order_by("hostname")
        return [{"id": row.pk, "hostname": row.hostname, "status": row.status} for row in rows]

    @api.post("/blocklist")
    def add_block(request, body: HostIn):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        if not user.is_staff:
            return error_response(request, 403)
        result = block_host(body.host)
        if result != "ok":
            return error_response(request, 422, fields={"request": result})
        return {"ok": True}
