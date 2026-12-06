"""Liveness probe. Failure details stay generic so a DSN cannot leak into the body or the log."""

from __future__ import annotations

import logging

from django.db import connection
from django.http import JsonResponse

logger = logging.getLogger("qr.health")


def database_is_up() -> bool:
    try:
        connection.ensure_connection()
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        logger.error(
            "health_database_unavailable",
            extra={"event": "health", "error_type": "database"},
        )
        return False
    return True


def healthz(request):
    from django.conf import settings

    database = "ok" if database_is_up() else "unavailable"
    status = "ok" if database == "ok" else "unavailable"
    body = {
        "status": status,
        "checks": {"database": database},
        "version": settings.APP_VERSION,
    }
    return JsonResponse(body, status=200 if status == "ok" else 503)
