"""Owner analytics. Collection stays off until the flag is enabled."""

from __future__ import annotations

from django.http import HttpResponse
from ninja import Schema

from apps.analytics.models import Geofence, NotifyPref
from apps.analytics.notify import pref_for
from apps.analytics.report import csv_bytes, pdf_bytes, summary
from apps.analytics.utm import metrika_preset
from apps.api.auth_api import actor, guard
from apps.redirect.safety import check_url
from infrastructure.errors import error_response


class NotifyIn(Schema):
    digest: str = "off"
    alertMin: int = 0


class FenceIn(Schema):
    ident: str
    lat: str
    lng: str
    radius: int
    url: str


class PresetIn(Schema):
    campaign: str = ""
    content: str = ""
    medium: str = "qr"


def _user(request):
    found = guard(request)
    if isinstance(found, HttpResponse):
        return found
    return found


def register(api) -> None:
    @api.get("/analytics/summary")
    def analytics_summary(
        request,
        start: str = "",
        end: str = "",
        code: str = "",
        folder: int = 0,
        campaign: str = "",
    ):
        user = actor(request)
        if user is None:
            return error_response(request, 401)
        return summary(user.id, start, end, code, folder, campaign)

    @api.get("/analytics/export")
    def analytics_export(
        request,
        format: str = "csv",
        start: str = "",
        end: str = "",
        code: str = "",
        folder: int = 0,
        campaign: str = "",
    ):
        user = actor(request)
        if user is None:
            return error_response(request, 401)
        body = summary(user.id, start, end, code, folder, campaign)
        if format == "pdf":
            payload = pdf_bytes(body)
            kind = "application/pdf"
            name = "analytics.pdf"
        else:
            payload = csv_bytes(body)
            kind = "text/csv; charset=utf-8"
            name = "analytics.csv"
        response = HttpResponse(payload, content_type=kind)
        response["Content-Disposition"] = f'attachment; filename="{name}"'
        response["X-Robots-Tag"] = "noindex, nofollow"
        return response

    @api.get("/analytics/notify")
    def analytics_notify_get(request):
        user = actor(request)
        if user is None:
            return error_response(request, 401)
        row = pref_for(user)
        return _notify_body(row)

    @api.post("/analytics/notify")
    def analytics_notify_post(request, body: NotifyIn):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        if body.digest not in {"off", "daily", "weekly"} or body.alertMin < 0:
            return error_response(request, 422, fields={"request": "notify"})
        row = pref_for(user)
        if row.unsubscribed_at is not None:
            return error_response(request, 403, fields={"request": "unsubscribed"})
        row.digest = body.digest
        row.alert_min = body.alertMin
        row.save(update_fields=["digest", "alert_min"])
        return _notify_body(row)

    @api.post("/analytics/fences")
    def analytics_fence(request, body: FenceIn):
        user = _user(request)
        if isinstance(user, HttpResponse):
            return user
        if not 1 <= body.radius <= 500000:
            return error_response(request, 422, fields={"request": "radius"})
        try:
            url = check_url(body.url)
        except ValueError:
            return error_response(request, 422, fields={"request": "url"})
        try:
            lat = round(float(body.lat), 5)
            lng = round(float(body.lng), 5)
        except ValueError:
            return error_response(request, 422, fields={"request": "point"})
        if abs(lat) > 90 or abs(lng) > 180:
            return error_response(request, 422, fields={"request": "point"})
        row = Geofence.objects.create(
            owner=user,
            ident=body.ident.strip().lower()[:64],
            lat=lat,
            lng=lng,
            radius_m=body.radius,
            url=url,
        )
        return {"id": row.pk}

    @api.post("/analytics/utm-preset")
    def analytics_preset(request, body: PresetIn):
        user = actor(request)
        if user is None:
            return error_response(request, 401)
        return metrika_preset(body.campaign, body.content, body.medium)


def _notify_body(row: NotifyPref) -> dict:
    return {
        "digest": row.digest,
        "alertMin": row.alert_min,
        "unsubscribed": row.unsubscribed_at is not None,
    }
