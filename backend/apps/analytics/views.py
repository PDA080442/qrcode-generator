"""Unsubscribe and the optional location page. The redirect itself stays a 302."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_protect

from apps.analytics.collect import save_fix
from apps.analytics.notify import apply_unsubscribe
from apps.analytics.report import matching_fence
from apps.redirect.models import QrDestination
from infrastructure.errors import error_response


def _page(request, context: dict, status: int) -> HttpResponse:
    response = render(request, "analytics_place.html", context, status=status)
    response["Cache-Control"] = "no-store"
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


def unsubscribe(request, token: str):
    apply_unsubscribe(token)
    response = render(request, "analytics_unsubscribed.html", status=200)
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


def _coord(raw: str):
    try:
        value = Decimal(raw)
    except (InvalidOperation, TypeError):
        return None
    return value


@csrf_protect
def place(request, key: str):
    ident = key.strip().lower()
    row = QrDestination.objects.filter(key=ident, status="active").first()
    if row is None:
        return _page(request, {"state": "missing"}, 404)
    if request.method != "POST":
        return _page(request, {"state": "form"}, 200)
    if request.POST.get("consent") != "yes":
        return _page(request, {"state": "consent"}, 403)
    if not settings.ANALYTICS_COLLECTION:
        return error_response(
            request, 403, message_key="errors.analytics_off", code="analytics_off"
        )
    lat = _coord(request.POST.get("lat", ""))
    lng = _coord(request.POST.get("lng", ""))
    if lat is None or lng is None or abs(lat) > 90 or abs(lng) > 180:
        return _page(request, {"state": "form"}, 422)
    saved = save_fix(row.owner_id, ident, lat, lng)
    if saved is None:
        return error_response(
            request, 403, message_key="errors.analytics_off", code="analytics_off"
        )
    target = matching_fence(ident, lat, lng)
    if target:
        response = HttpResponse(status=302)
        response["Location"] = target
        response["Cache-Control"] = "no-store"
        return response
    return _page(request, {"state": "saved"}, 200)
