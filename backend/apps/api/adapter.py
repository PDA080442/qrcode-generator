"""Provisional HTTP adapter (OD-05).

Django Ninja is the current implementation. Error bodies, the /api/v1 prefix,
and the OpenAPI document are owned by this package so a later switch to
Django REST framework stays local. This is not a locked decision.
"""

from __future__ import annotations

import json
import logging

from django.conf import settings
from django.http import Http404, HttpResponse
from ninja import NinjaAPI, Schema
from ninja.errors import HttpError, ValidationError

from infrastructure.errors import error_response
from infrastructure.metrics import increment
from infrastructure.middleware import log_path
from infrastructure.queue import queue_from_settings
from infrastructure.tasks import pop_render

logger = logging.getLogger("qr.api")

api = NinjaAPI(
    title="QR API",
    version=settings.APP_VERSION,
    urls_namespace="api-v1",
    docs_url=None,
    openapi_url="/openapi.json",
)


class MetaOut(Schema):
    version: str
    build: str


def _fields_from_validation(exc: ValidationError) -> dict[str, str]:
    fields: dict[str, str] = {}
    for err in exc.errors:
        loc = err.get("loc", [])
        parts = [str(part) for part in loc if part not in {"body", "query", "path"}]
        name = ".".join(parts) or "non_field"
        fields[name] = str(err.get("msg", ""))
    return fields


@api.exception_handler(ValidationError)
def on_validation(request, exc: ValidationError):
    return error_response(request, 422, fields=_fields_from_validation(exc))


@api.exception_handler(HttpError)
def on_http_error(request, exc: HttpError):
    status = int(exc.status_code)
    known = {400, 401, 403, 404, 422, 429}
    return error_response(request, status if status in known else 400)


@api.exception_handler(Http404)
def on_not_found(request, exc: Http404):
    return error_response(request, 404)


@api.exception_handler(Exception)
def on_unexpected(request, exc: Exception):
    increment("errors_total")
    logger.error(
        "api_error",
        extra={
            "event": "error",
            "error_type": type(exc).__name__,
            "path": log_path(request.path),
        },
    )
    return error_response(request, 500)


@api.get("/meta", response=MetaOut, tags=["service"])
def meta(request):
    return {"version": settings.APP_VERSION, "build": settings.BUILD_NUMBER}


class RenderIn(Schema):
    kind: str
    fields: dict | None = None
    ecc: str | None = None
    format: str = "svg"
    style: dict | None = None
    pixels: int = 512


@api.post("/render")
def render_code(request, body: RenderIn):
    spec = {
        "kind": body.kind,
        "fields": body.fields or {},
        "ecc": body.ecc,
        "format": body.format,
        "style": body.style or {},
        "pixels": body.pixels,
    }
    try:
        queue = queue_from_settings()
        job_id = queue.enqueue("render_static", spec)
    except ValueError as exc:
        code = exc.args[0] if exc.args else "invalid"
        return error_response(request, 422, fields={"request": str(code)})
    if queue.backend_name != "inline":
        return HttpResponse(
            json.dumps({"job_id": job_id, "status": "queued"}),
            status=202,
            content_type="application/json",
        )
    found = pop_render(job_id)
    if found is None:
        return error_response(request, 500)
    data, content_type = found
    return HttpResponse(data, content_type=content_type)


def _mount() -> None:
    from apps.api.analytics_api import register as register_analytics
    from apps.api.auth_api import register as register_auth
    from apps.api.cabinet_api import register as register_cabinet
    from apps.api.developer_api import register as register_developer
    from apps.api.dynamic_api import register as register_dynamic
    from apps.api.me_api import register as register_me
    from apps.api.orgs_api import register as register_orgs
    from apps.api.public_api import register as register_public
    from apps.api.rf_api import register as register_rf

    register_auth(api)
    register_cabinet(api)
    register_dynamic(api)
    register_analytics(api)
    register_orgs(api)
    register_developer(api)
    register_public(api)
    register_rf(api)
    register_me(api)


_mount()
