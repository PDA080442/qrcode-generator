"""Public redirect, short link, landing, embed, status, and report paths."""

from __future__ import annotations

from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_protect

from apps.redirect.models import CustomDomain, LandingPage
from apps.redirect.rules import language_name
from apps.redirect.service import (
    add_report,
    decide,
    gate_cookie,
    gate_open,
    host_scope,
    landing_for_host,
    load_destination,
    load_short,
    mark_expired,
    note_hit,
)
from infrastructure.errors import error_response
from infrastructure.metrics import increment

GATE_STATUS = {"missing": 404, "disabled": 403, "expired": 410, "retired": 410}


def _ua(request) -> str:
    return request.META.get("HTTP_USER_AGENT", "")


def _language(request) -> str:
    return language_name(request.META.get("HTTP_ACCEPT_LANGUAGE", ""))


def _geo(request) -> str:
    if settings.GEO_SOURCE == "header":
        raw = request.headers.get("X-QR-Geo", "").strip().lower()
        if len(raw) == 2 and raw.isalpha():
            return raw
        return ""
    if settings.GEO_SOURCE == "local":
        from apps.analytics.collect import client_ip
        from apps.analytics.geo import country_for

        return country_for(client_ip(request))
    return ""


def _page(request, template: str, context: dict, status: int) -> HttpResponse:
    response = render(request, template, context, status=status)
    response["Cache-Control"] = "no-store"
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


def _gate(request, state: str, status: int | None = None) -> HttpResponse:
    code = status if status is not None else GATE_STATUS.get(state, 404)
    return _page(request, "redirect_gate.html", {"state": state, "host": ""}, code)


def _redirect(url: str) -> HttpResponse:
    response = HttpResponse(status=settings.REDIRECT_STATUS)
    response["Location"] = url
    response["Cache-Control"] = "no-store"
    response["Referrer-Policy"] = "no-referrer"
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


def _finish(request, kind: str, ident: str, record: dict, result: dict) -> HttpResponse:
    if result["action"] == "expire":
        mark_expired(kind, ident)
        note_hit(kind, ident, False, request, record)
        return _gate(request, "expired")
    if result["action"] == "gate":
        note_hit(kind, ident, False, request, record)
        return _gate(request, result["state"])
    if result["action"] == "password":
        return _page(
            request,
            "redirect_gate.html",
            {"state": "password", "host": ""},
            result["status"],
        )
    if result["action"] == "warning":
        note_hit(kind, ident, False, request, record)
        return _page(
            request,
            "redirect_gate.html",
            {"state": "warning", "host": result["host"]},
            200,
        )
    note_hit(kind, ident, True, request, record, result.get("variant", ""))
    increment("redirect_total")
    response = _redirect(result["url"])
    posted = request.POST.get("password") if request.method == "POST" else None
    if posted is not None and record.get("password_hash"):
        response.set_cookie(
            "qr_gate",
            gate_cookie(kind, ident),
            max_age=12 * 3600,
            httponly=True,
            samesite="Lax",
            secure=settings.SESSION_COOKIE_SECURE,
        )
    return response


@csrf_protect
def redirect_key(request, key: str):
    if request.method not in {"GET", "HEAD", "POST"}:
        return HttpResponse(status=405)
    ident = key.strip().lower()
    scope = host_scope(request)
    if scope == "deny":
        return _gate(request, "missing")
    record = load_destination(ident)
    if record is None or (isinstance(scope, int) and record["owner_id"] != scope):
        increment("redirect_miss")
        return _gate(request, "missing")
    posted = request.POST.get("password") if request.method == "POST" else None
    result = decide(
        record,
        ua=_ua(request),
        language=_language(request),
        geo=_geo(request),
        unlocked=gate_open(request, "qr", ident),
        posted=posted,
    )
    return _finish(request, "qr", ident, record, result)


@csrf_protect
def short_link(request, slug: str):
    if request.method not in {"GET", "HEAD", "POST"}:
        return HttpResponse(status=405)
    ident = slug.strip().lower()
    scope = host_scope(request)
    if scope == "deny":
        return _gate(request, "missing")
    record = load_short(ident)
    if record is None or (isinstance(scope, int) and record["owner_id"] != scope):
        return _gate(request, "missing")
    posted = request.POST.get("password") if request.method == "POST" else None
    result = decide(
        record,
        ua=_ua(request),
        language=_language(request),
        geo=_geo(request),
        unlocked=gate_open(request, "short", ident),
        posted=posted,
    )
    return _finish(request, "short", ident, record, result)


def _render_landing(request, page: LandingPage) -> HttpResponse:
    if settings.ANALYTICS_COLLECTION:
        note_hit(
            "landing",
            page.slug,
            True,
            request,
            {"owner_id": page.owner_id, "utm": {}},
            "",
        )
    return _page(
        request,
        "landing_page.html",
        {"title": page.title, "kind": page.kind, "blocks": page.blocks or []},
        200,
    )


def landing_page(request, slug: str):
    page = LandingPage.objects.filter(slug=slug.strip().lower(), status="published").first()
    if page is None:
        return _gate(request, "missing")
    return _render_landing(request, page)


def landing_form(request, slug: str):
    del slug
    return error_response(request, 403, message_key="errors.forms_closed", code="forms_closed")


def hosted_page(request):
    if request.path not in {"", "/"}:
        return None
    host = request.get_host().split(":")[0].lower().rstrip(".")
    base = settings.LANDING_BASE_HOST.strip().lower().rstrip(".")
    claimed = CustomDomain.objects.filter(hostname=host).exists()
    subdomain = bool(base) and host.endswith("." + base)
    if not claimed and not subdomain:
        return None
    page = landing_for_host(request)
    if page is None:
        return _gate(request, "missing")
    return _render_landing(request, page)


def embed_code(request, key: str):
    ident = key.strip().lower()
    record = load_destination(ident)
    if record is None:
        return _gate(request, "missing")
    base = settings.PUBLIC_BASE_URL.strip().rstrip("/")
    if not base:
        base = request.build_absolute_uri("/").rstrip("/")
    return _page(request, "embed_code.html", {"url": f"{base}/r/{ident}"}, 200)


def status_page(request):
    import shutil

    from django.db import connection

    ok = True
    try:
        connection.ensure_connection()
    except Exception:
        ok = False
    queue = settings.QUEUE_BACKEND if settings.QUEUE_BACKEND in {"inline", "celery"} else "other"
    disk_free = None
    if settings.STORAGE_BACKEND == "local" and settings.STORAGE_LOCAL_ROOT:
        try:
            disk_free = shutil.disk_usage(settings.STORAGE_LOCAL_ROOT).free
        except OSError:
            disk_free = None
    response = _page(
        request,
        "status_page.html",
        {
            "ok": ok,
            "queue": queue,
            "channel": bool(settings.STATUS_CHANNEL.strip()),
            "storage": settings.STORAGE_BACKEND,
            "disk_free": disk_free,
            "log_max_bytes": settings.LOG_MAX_BYTES,
            "log_backup_count": settings.LOG_BACKUP_COUNT,
        },
        200 if ok else 503,
    )
    return response


@csrf_protect
def abuse_report(request):
    if request.method != "POST":
        return _gate(request, "missing")
    result = add_report(request.POST.get("host", ""), request.POST.get("note", ""))
    if result != "ok":
        return _gate(request, "missing", 422)
    return _page(request, "redirect_gate.html", {"state": "reported", "host": ""}, 200)
