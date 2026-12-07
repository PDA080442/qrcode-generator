"""Session routes for keys, webhooks, bulk, and connectors.

These routes do not accept a bearer key. Minting a key stays behind the session.
"""

from __future__ import annotations

from django.http import HttpResponse
from ninja import Schema

from apps.api.access import issue_key, revoke_key
from apps.api.auth_api import guard
from apps.api.bulk import TEMPLATE, describe, error_csv, start_job
from apps.api.connectors import catalog, check_account, present, save_account
from apps.api.hooks import pause_endpoint, save_endpoint
from apps.api.models import (
    ApiKey,
    ApiUsage,
    BulkJob,
    IntegrationAccount,
    WebhookDelivery,
    WebhookEndpoint,
)
from infrastructure.errors import error_response
from infrastructure.storage import storage_from_settings


class KeyIn(Schema):
    name: str
    scopes: list
    organization: int | None = None


class HookIn(Schema):
    url: str
    events: list
    organization: int | None = None


class BulkIn(Schema):
    csv: str
    style: dict | None = None


class IntegrationIn(Schema):
    kind: str
    name: str
    token: str = ""
    organization: int | None = None


def _user(request):
    found = guard(request)
    if isinstance(found, HttpResponse):
        return found
    return found


def _problem(request, code: str):
    if code == "missing":
        return error_response(request, 404, fields={"request": code})
    if code == "forbidden":
        return error_response(request, 403, fields={"request": code})
    if code == "limit":
        return error_response(request, 422, fields={"request": code})
    return error_response(request, 422, fields={"request": code})


def register(api) -> None:
    @api.post("/developer/keys", tags=["developer"])
    def add_key(request, body: KeyIn):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        created = issue_key(user, body.name, body.scopes, body.organization)
        if isinstance(created, str):
            return _problem(request, created)
        key, token = created
        return {
            "id": str(key.id),
            "prefix": key.prefix,
            "token": token,
            "scopes": key.scopes,
        }

    @api.get("/developer/keys", tags=["developer"])
    def keys(request):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        rows = ApiKey.objects.filter(owner=user).order_by("-created_at")
        return [
            {
                "id": str(row.id),
                "name": row.name,
                "prefix": row.prefix,
                "scopes": row.scopes,
                "revoked": row.revoked_at is not None,
                "lastUsed": row.last_used_at.isoformat() if row.last_used_at else "",
            }
            for row in rows
        ]

    @api.post("/developer/keys/{key_id}/revoke", tags=["developer"])
    def revoke(request, key_id: str):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        result = revoke_key(user, key_id)
        if result != "ok":
            return _problem(request, result)
        return {"ok": True}

    @api.get("/developer/keys/{key_id}/usage", tags=["developer"])
    def usage(request, key_id: str):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        key = ApiKey.objects.filter(owner=user, pk=key_id).first()
        if key is None:
            return error_response(request, 404)
        rows = ApiUsage.objects.filter(key=key).order_by("-created_at")[:50]
        return [
            {
                "method": row.method,
                "path": row.path,
                "status": row.status,
                "at": row.created_at.isoformat(),
            }
            for row in rows
        ]

    @api.post("/developer/webhooks", tags=["developer"])
    def add_hook(request, body: HookIn):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        created = save_endpoint(user, body.url, body.events, body.organization)
        if isinstance(created, str):
            return _problem(request, created)
        row, secret = created
        return {"id": row.pk, "url": row.url, "events": row.events, "secret": secret}

    @api.get("/developer/webhooks", tags=["developer"])
    def hooks(request):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        rows = WebhookEndpoint.objects.filter(owner=user).order_by("-created_at")
        return [
            {"id": row.pk, "url": row.url, "events": row.events, "active": row.active}
            for row in rows
        ]

    @api.get("/developer/webhooks/{hook_id}/deliveries", tags=["developer"])
    def deliveries(request, hook_id: int):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        hook = WebhookEndpoint.objects.filter(owner=user, pk=hook_id).first()
        if hook is None:
            return error_response(request, 404)
        rows = WebhookDelivery.objects.filter(endpoint=hook).order_by("-created_at")[:50]
        return [
            {
                "event": row.event,
                "status": row.status,
                "attempt": row.attempt,
                "response": row.response_code,
                "at": row.created_at.isoformat(),
            }
            for row in rows
        ]

    @api.post("/developer/webhooks/{hook_id}/pause", tags=["developer"])
    def pause(request, hook_id: int):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        result = pause_endpoint(user, hook_id)
        if result != "ok":
            return _problem(request, result)
        return {"ok": True}

    @api.get("/developer/bulk-template", tags=["developer"])
    def bulk_template(request):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        return HttpResponse(TEMPLATE, content_type="text/csv; charset=utf-8")

    @api.post("/developer/bulk", tags=["developer"])
    def bulk(request, body: BulkIn):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        job = start_job(user, body.csv, body.style)
        if isinstance(job, str):
            return _problem(request, job)
        return describe(job)

    @api.get("/developer/bulk/{job_id}", tags=["developer"])
    def bulk_status(request, job_id: str):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        job = BulkJob.objects.filter(owner=user, pk=job_id).first()
        if job is None:
            return error_response(request, 404)
        return describe(job)

    @api.get("/developer/bulk/{job_id}/errors", tags=["developer"])
    def bulk_errors(request, job_id: str):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        job = BulkJob.objects.filter(owner=user, pk=job_id).first()
        if job is None:
            return error_response(request, 404)
        return HttpResponse(error_csv(job), content_type="text/csv; charset=utf-8")

    @api.get("/developer/bulk/{job_id}/archive", tags=["developer"])
    def bulk_archive(request, job_id: str):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        job = BulkJob.objects.filter(owner=user, pk=job_id).first()
        if job is None or not job.archive_key:
            return error_response(request, 404)
        data = storage_from_settings().get(job.archive_key)
        response = HttpResponse(data, content_type="application/zip")
        response["Content-Disposition"] = 'attachment; filename="codes.zip"'
        return response

    @api.get("/developer/integrations", tags=["developer"])
    def integrations(request):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        rows = IntegrationAccount.objects.filter(owner=user).order_by("-created_at")
        return {"catalog": catalog(), "accounts": [present(row) for row in rows]}

    @api.post("/developer/integrations", tags=["developer"])
    def add_integration(request, body: IntegrationIn):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        created = save_account(user, body.kind, body.name, body.token, body.organization)
        if isinstance(created, str):
            return _problem(request, created)
        return present(created)

    @api.post("/developer/integrations/{item_id}/check", tags=["developer"])
    def check_integration(request, item_id: int):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        result = check_account(user, item_id)
        if isinstance(result, str):
            return _problem(request, result)
        return result
