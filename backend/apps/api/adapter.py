"""Provisional HTTP adapter (OD-05).

Django Ninja is the current implementation. Error bodies, the /api/v1 prefix,
and the OpenAPI document are owned by this package so a later switch to
Django REST framework stays local. This is not a locked decision.
"""

from __future__ import annotations

import logging

from django.conf import settings
from django.http import Http404
from ninja import NinjaAPI, Schema
from ninja.errors import HttpError, ValidationError

from infrastructure.errors import error_response
from infrastructure.metrics import increment
from infrastructure.middleware import log_path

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
    return error_response(request, status if status in {400, 404, 422, 429} else 400)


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
