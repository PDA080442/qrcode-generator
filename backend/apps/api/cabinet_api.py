"""Cabinet and upload routes. Each one checks the caller's object role."""

from __future__ import annotations

from django.http import HttpResponse
from ninja import File, Schema
from ninja.files import UploadedFile

from apps.api.auth_api import actor, guard
from apps.codes.access import allows
from apps.codes.cabinet import (
    bulk,
    clone_code,
    create_code,
    detail,
    grant,
    list_codes,
    save_template,
    summary,
    update_design,
)
from apps.codes.models import Asset, DesignTemplate, Folder, QrCode, Tag
from apps.codes.uploads import store_upload
from infrastructure.errors import error_response
from infrastructure.storage import storage_from_settings

UPLOAD = File(...)


class CodeIn(Schema):
    title: str
    kind: str
    payload: str
    ecc: str = "M"
    version: int = 0
    style: dict | None = None
    folder: int | None = None
    mode: str = "static"
    password: str = ""
    expiresAt: str = ""
    rules: list | None = None


class DesignIn(Schema):
    title: str | None = None
    style: dict | None = None
    status: str | None = None
    folder: int | None = None
    tags: list[str] | None = None


class BulkIn(Schema):
    ids: list[str]
    action: str
    folder: int | None = None
    tag: str = ""


class NameIn(Schema):
    name: str
    style: dict | None = None


class GrantIn(Schema):
    email: str
    role: str


def _user(request):
    found = guard(request)
    if isinstance(found, HttpResponse):
        return found
    return found


def _owned_code(user, code_id: str):
    code = QrCode.objects.filter(pk=code_id).first()
    if code is None or not allows(user, code, "viewer"):
        return None
    return code


def register(api) -> None:
    @api.get("/codes")
    def codes(
        request,
        q: str = "",
        kind: str = "",
        folder: str = "",
        tag: str = "",
        status: str = "",
    ):
        user = actor(request)
        if user is None:
            return error_response(request, 401)
        rows = list_codes(user, q, kind, folder, tag, status)
        return [summary(user, row) for row in rows]

    @api.post("/codes")
    def add_code(request, body: CodeIn):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        if body.mode == "dynamic":
            from apps.redirect.service import create_dynamic

            created = create_dynamic(
                user,
                request,
                body.title,
                body.kind,
                body.payload,
                body.ecc,
                body.version,
                body.style,
                body.folder,
                body.password,
                body.expiresAt,
                body.rules,
            )
        elif body.mode == "static":
            created = create_code(
                user,
                body.title,
                body.kind,
                body.payload,
                body.ecc,
                body.version,
                body.style,
                body.folder,
            )
        else:
            return error_response(request, 422, fields={"request": "mode"})
        if isinstance(created, str):
            status = 403 if created == "forbidden" else 422
            return error_response(request, status, fields={"request": created})
        return detail(user, created)

    @api.get("/codes/{code_id}")
    def one_code(request, code_id: str):
        user = actor(request)
        if user is None:
            return error_response(request, 401)
        code = _owned_code(user, code_id)
        if code is None:
            return error_response(request, 404)
        return detail(user, code)

    @api.patch("/codes/{code_id}")
    def edit_code(request, code_id: str, body: DesignIn):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        code = _owned_code(user, code_id)
        if code is None:
            return error_response(request, 404)
        changes = body.model_dump(exclude_unset=True)
        result = update_design(user, code, changes)
        if result != "ok":
            status = 403 if result == "forbidden" else 422
            return error_response(request, status, fields={"request": result})
        code.refresh_from_db()
        return detail(user, code)

    @api.delete("/codes/{code_id}")
    def remove_code(request, code_id: str):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        code = _owned_code(user, code_id)
        if code is None:
            return error_response(request, 404)
        if not allows(user, code, "owner"):
            return error_response(request, 403)
        code.delete()
        return {"ok": True}

    @api.post("/codes/{code_id}/clone")
    def clone(request, code_id: str):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        code = _owned_code(user, code_id)
        if code is None:
            return error_response(request, 404)
        copy = clone_code(user, code)
        if copy is None:
            return error_response(request, 403)
        return detail(user, copy)

    @api.post("/cabinet/bulk")
    def bulk_codes(request, body: BulkIn):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        result = bulk(user, body.ids, body.action, body.folder, body.tag)
        if result != "ok":
            status = 403 if result == "forbidden" else 422
            return error_response(request, status, fields={"request": result})
        return {"ok": True}

    @api.post("/codes/{code_id}/grants")
    def add_grant(request, code_id: str, body: GrantIn):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        code = _owned_code(user, code_id)
        if code is None:
            return error_response(request, 404)
        result = grant(user, code, body.email, body.role)
        if result != "ok":
            status = 403 if result == "forbidden" else 422
            return error_response(request, status, fields={"request": result})
        return {"ok": True}

    @api.get("/folders")
    def folders(request):
        user = actor(request)
        if user is None:
            return error_response(request, 401)
        from django.db.models import Q

        from apps.orgs.models import Membership

        org_ids = Membership.objects.filter(user=user, status="active").values("organization_id")
        rows = Folder.objects.filter(
            Q(owner=user, organization__isnull=True) | Q(organization_id__in=org_ids)
        )
        return [{"id": row.pk, "name": row.name} for row in rows]

    @api.post("/folders")
    def add_folder(request, body: NameIn):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        name = body.name.strip()
        if not name or len(name) > 80:
            return error_response(request, 422, fields={"name": "invalid"})
        row = Folder.objects.create(owner=user, name=name)
        return {"id": row.pk, "name": row.name}

    @api.delete("/folders/{folder_id}")
    def remove_folder(request, folder_id: int):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        from apps.orgs.access import gate

        row = Folder.objects.filter(pk=folder_id).first()
        if row is None:
            return error_response(request, 404)
        if row.organization_id is None:
            if row.owner_id != user.id:
                return error_response(request, 404)
        else:
            _org, problem = gate(user, row.organization_id, "member")
            if problem:
                status = 403 if problem == "forbidden" else 404
                return error_response(request, status)
        row.delete()
        return {"ok": True}

    @api.get("/tags")
    def tags(request):
        user = actor(request)
        if user is None:
            return error_response(request, 401)
        return [{"id": row.pk, "name": row.name} for row in Tag.objects.filter(owner=user)]

    @api.post("/tags")
    def add_tag(request, body: NameIn):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        name = body.name.strip()[:40]
        if not name:
            return error_response(request, 422, fields={"name": "invalid"})
        row, _created = Tag.objects.get_or_create(owner=user, name=name)
        return {"id": row.pk, "name": row.name}

    @api.get("/templates")
    def templates(request):
        user = actor(request)
        if user is None:
            return error_response(request, 401)
        rows = DesignTemplate.objects.filter(owner=user).order_by("-created_at")
        return [{"id": row.pk, "name": row.name, "style": row.style} for row in rows]

    @api.post("/templates")
    def add_template(request, body: NameIn):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        result = save_template(user, body.name, body.style or {})
        if result != "ok":
            return error_response(request, 422, fields={"request": result})
        return {"ok": True}

    @api.post("/assets")
    def upload(request, file: UploadedFile = UPLOAD):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        data = file.read()
        try:
            asset = store_upload(user, data, file.content_type or "", file.name or "")
        except ValueError as exc:
            reason = exc.args[0] if exc.args else "type"
            return error_response(request, 422, fields={"file": str(reason)})
        return {
            "id": str(asset.id),
            "kind": asset.kind,
            "status": asset.status,
            "size": asset.size,
            "contentType": asset.content_type,
        }

    @api.get("/assets/{asset_id}")
    def download(request, asset_id: str):
        user = actor(request)
        if user is None:
            return error_response(request, 401)
        from apps.orgs.access import active

        asset = Asset.objects.filter(pk=asset_id, status="clean").first()
        if asset is None:
            return error_response(request, 404)
        if asset.owner_id != user.id and (
            asset.organization_id is None or active(user, asset.organization) is None
        ):
            return error_response(request, 404)
        try:
            data = storage_from_settings().get(asset.storage_key)
        except FileNotFoundError:
            return error_response(request, 404)
        response = HttpResponse(data, content_type=asset.content_type)
        response["X-Content-Type-Options"] = "nosniff"
        disposition = "inline" if asset.kind == "image" else "attachment"
        response["Content-Disposition"] = f'{disposition}; filename="file"'
        response["Cache-Control"] = "private, no-store"
        return response
