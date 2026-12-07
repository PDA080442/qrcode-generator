"""Server-rendered public pages and the app shell (provisional OD-04: Django templates)."""

from __future__ import annotations

import mimetypes
from pathlib import Path
from xml.sax.saxutils import escape

from django.conf import settings
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import render
from django.urls import reverse

from infrastructure.errors import error_response
from infrastructure.metrics import render as render_metrics

INDEXABLE_URLS = ("landing", "privacy", "offer", "rights", "help")


def public_base(request) -> str:
    if settings.PUBLIC_BASE_URL:
        return settings.PUBLIC_BASE_URL
    return f"{request.scheme}://{request.get_host()}"


def landing(request):
    from apps.redirect.views import hosted_page

    hosted = hosted_page(request)
    if hosted is not None:
        return hosted
    from apps.analytics.collect import note_showcase

    note_showcase()
    return render(request, "landing.html")


def privacy(request):
    from apps.pages.legal_text import sections
    from infrastructure.messages import locale_from_request

    return render(
        request,
        "legal/privacy.html",
        {"sections": sections(locale_from_request(request))},
    )


def offer(request):
    return render(request, "legal/offer.html")


def rights(request):
    return render(request, "legal/rights.html")


def cookies(request):
    from django.shortcuts import redirect
    from django.utils.http import url_has_allowed_host_and_scheme

    from apps.accounts.legal import record_consent

    choice = request.POST.get("choice", "")
    target = request.META.get("HTTP_REFERER", "/")
    if not url_has_allowed_host_and_scheme(target, {request.get_host()}):
        target = "/"
    if request.method != "POST" or choice not in {"necessary", "counters"}:
        return redirect(target)
    record_consent(None, "cookies", choice == "counters", "banner")
    response = redirect(target)
    response.set_cookie(
        "qr_cookies",
        choice,
        max_age=60 * 60 * 24 * 180,
        samesite="Lax",
        secure=settings.SESSION_COOKIE_SECURE,
    )
    return response


def help_page(request):
    return render(request, "help.html")


def support_page(request):
    from infrastructure.inspect import inspector_from_settings
    from infrastructure.storage import storage_from_settings

    closed = not settings.SUPPORT_INTAKE
    stored = False
    invalid = False
    if request.method == "POST":
        if closed:
            response = render(
                request,
                "support.html",
                {"closed": True, "stored": False, "invalid": False},
                status=403,
            )
            response["X-Robots-Tag"] = "noindex, nofollow"
            return response
        device = (request.POST.get("device") or "").strip()
        system = (request.POST.get("os") or "").strip()
        note = (request.POST.get("note") or "").strip()
        upload = request.FILES.get("code")
        data = upload.read() if upload is not None else b""
        if (
            not device
            or len(device) > 80
            or not system
            or len(system) > 80
            or len(note) > 400
            or not data
        ):
            invalid = True
        else:
            try:
                _status, cleaned, content_type = inspector_from_settings().scan(data, "image/png")
            except ValueError:
                invalid = True
            else:
                import secrets

                key = f"support/{secrets.token_hex(16)}.png"
                storage_from_settings().put(key, cleaned, content_type)
                meta = f"device={device}\nos={system}\nnote={note}\n".encode()
                storage_from_settings().put(key + ".txt", meta, "text/plain")
                stored = True
    response = render(
        request,
        "support.html",
        {"closed": closed and request.method == "POST", "stored": stored, "invalid": invalid},
    )
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


def api_guide(request):
    response = render(request, "api_guide.html")
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


def limits_page(request):
    rules = (settings.RATELIMIT_RULES or "").strip()
    response = render(
        request,
        "limits.html",
        {
            "api_rate_limit": settings.API_RATE_LIMIT,
            "api_rate_window": settings.API_RATE_WINDOW,
            "bulk_row_limit": settings.BULK_ROW_LIMIT,
            "rules_set": rules not in {"", "{}"},
        },
    )
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


def errors_page(request):
    response = render(request, "errors.html")
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


def robots(request):
    base = public_base(request)
    crawl = "Allow: /" if settings.PUBLIC_INDEX else "Disallow: /"
    body = "\n".join(
        [
            "User-agent: *",
            crawl,
            "Disallow: /app/",
            "Disallow: /api/",
            "Disallow: /limits/",
            "Disallow: /errors/",
            "Disallow: /r/",
            "Disallow: /s/",
            "Disallow: /p/",
            "Disallow: /e/",
            "Disallow: /status/",
            "Disallow: /support/",
            "Disallow: /n/",
            "Disallow: /metrics",
            "Disallow: /healthz",
            "Disallow: /admin/",
            f"Disallow: /{settings.DJANGO_ADMIN_PATH}/",
            "",
            f"Sitemap: {base}/sitemap.xml",
            "",
        ]
    )
    return HttpResponse(body, content_type="text/plain; charset=utf-8")


def sitemap(request):
    base = public_base(request)
    locations = [base + reverse(name) for name in INDEXABLE_URLS]
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for location in locations:
        lines.append("  <url>")
        lines.append(f"    <loc>{escape(location)}</loc>")
        lines.append("  </url>")
    lines.append("</urlset>")
    lines.append("")
    return HttpResponse("\n".join(lines), content_type="application/xml; charset=utf-8")


def metrics(request):
    response = HttpResponse(render_metrics(), content_type="text/plain; charset=utf-8")
    response["X-Robots-Tag"] = "noindex, nofollow"
    response["Cache-Control"] = "no-store"
    return response


def app_shell(request, asset: str = ""):
    dist = Path(settings.FRONTEND_DIST).resolve()
    relative = asset.strip("/")
    if relative:
        candidate = (dist / relative).resolve()
        if dist != candidate and dist not in candidate.parents:
            raise Http404
        if candidate.is_file():
            content_type = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
            response = FileResponse(candidate.open("rb"), content_type=content_type)
            response["X-Robots-Tag"] = "noindex, nofollow"
            response["X-Content-Type-Options"] = "nosniff"
            return response
        if "." in Path(relative).name:
            raise Http404
    index = dist / "index.html"
    if index.is_file():
        response = FileResponse(index.open("rb"), content_type="text/html; charset=utf-8")
    else:
        response = render(request, "app_placeholder.html")
    response["X-Robots-Tag"] = "noindex, nofollow"
    response["Cache-Control"] = "no-store"
    return response


def not_found(request, exception):
    if request.path.startswith("/api/"):
        return error_response(request, 404)
    response = render(request, "404.html", status=404)
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


def server_error(request):
    if request.path.startswith("/api/"):
        return error_response(request, 500)
    response = render(request, "500.html", status=500)
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response
