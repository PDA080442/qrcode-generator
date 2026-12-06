"""Event capture. ANALYTICS_COLLECTION defaults to off, including in production."""

from __future__ import annotations

import hashlib
import ipaddress
from datetime import date, datetime, timedelta

from django.conf import settings
from django.db import IntegrityError, connection, transaction
from django.db.models import F
from django.utils import timezone

from apps.analytics.geo import country_for
from apps.analytics.models import ClickEvent, GpsFix, ScanAggregate, ScanEvent, ShowcaseDay
from apps.redirect.rules import device_name, os_name

_BOTS = (
    "facebookexternalhit",
    "facebot",
    "twitterbot",
    "telegrambot",
    "slackbot",
    "linkedinbot",
    "discordbot",
    "googlebot",
    "bingbot",
    "applebot",
    "vkshare",
    "skypeuripreview",
    "iframely",
    "embedly",
    "yandexbot",
    "petalbot",
    "bytespider",
    "google-inspectiontool",
    "whatsapp/2",
)
_TABLES = {"scan_events", "click_events"}


def is_bot(ua: str) -> bool:
    low = (ua or "").lower()
    return any(token in low for token in _BOTS)


def client_ip(request) -> str:
    if settings.TRUST_PROXY:
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "") or ""


def truncate_ip(ip: str) -> str:
    try:
        addr = ipaddress.ip_address((ip or "").strip())
    except ValueError:
        return ""
    if isinstance(addr, ipaddress.IPv4Address):
        parts = str(addr).split(".")
        return ".".join([*parts[:3], "0"])
    network = ipaddress.ip_network(f"{addr}/48", strict=False)
    return str(network.network_address)


def ip_token(ip: str) -> str:
    mode = settings.SCAN_IP_MODE
    if mode == "none":
        return ""
    short = truncate_ip(ip)
    if mode == "truncated":
        return short
    if mode == "hash":
        material = f"{settings.SCAN_VISITOR_SALT}|{short}".encode()
        return hashlib.sha256(material).hexdigest()[:32]
    if mode == "full":
        return (ip or "")[:64]
    return ""


def visitor_key(ip: str, day: date, device: str, system: str, language: str) -> str:
    material = "|".join(
        [
            settings.SCAN_VISITOR_SALT,
            day.isoformat(),
            truncate_ip(ip),
            device,
            system,
            language,
        ]
    )
    return hashlib.sha256(material.encode()).hexdigest()


def referer_host(request) -> str:
    raw = request.META.get("HTTP_REFERER", "")
    if "://" not in raw:
        return ""
    host = raw.split("://", 1)[1].split("/", 1)[0].split("@")[-1].split(":")[0]
    return host.lower()[:253]


def country_of(request) -> str:
    if settings.GEO_SOURCE == "header":
        raw = request.headers.get("X-QR-Geo", "").strip().lower()
        if len(raw) == 2 and raw.isalpha():
            return raw
        return ""
    if settings.GEO_SOURCE == "local":
        return country_for(client_ip(request))
    return ""


def build_event(request, kind: str, ident: str, record: dict, variant: str) -> dict:
    ua = request.META.get("HTTP_USER_AGENT", "")
    device = device_name(ua)
    system = os_name(ua)
    language = (record.get("language") or "")[:8]
    ip = client_ip(request)
    moment = timezone.now()
    utm = record.get("utm") if isinstance(record.get("utm"), dict) else {}
    source = str(utm.get("utm_source") or "")[:80] or referer_host(request)
    campaign = str(utm.get("utm_campaign") or record.get("campaign") or "")[:80]
    window = max(1, int(settings.SCAN_DEDUPE_SECONDS))
    bucket = int(moment.timestamp()) // window
    visitor = visitor_key(ip, moment.date(), device, system, language)
    digest = hashlib.sha256(f"{kind}|{ident}|{visitor}|{bucket}".encode()).hexdigest()
    return {
        "kind": kind,
        "ident": ident[:64],
        "owner_id": record.get("owner_id"),
        "code_id": record.get("code_id") or None,
        "folder_id": record.get("folder_id"),
        "campaign": campaign,
        "occurred_at": moment.isoformat(),
        "variant": (variant or "")[:16],
        "ip_token": ip_token(ip),
        "device": device,
        "os_name": system,
        "language": language,
        "country": country_of(request),
        "referer_host": referer_host(request),
        "source": source,
        "consent": False,
        "visitor_key": visitor,
        "dedupe_key": digest,
        "subject": "landing" if kind == "landing" else "qr",
    }


def owner_skip(request, owner_id) -> bool:
    if request.headers.get("X-QR-Check") == "1":
        return True
    if owner_id is None:
        return False
    from apps.accounts.services import cookie_user

    user = cookie_user(request)
    return user is not None and user.id == owner_id


def ensure_month(table: str, day: date) -> None:
    if table not in _TABLES:
        raise ValueError("table")
    start = day.replace(day=1)
    if start.month == 12:
        end = date(start.year + 1, 1, 1)
    else:
        end = date(start.year, start.month + 1, 1)
    name = f"{table}_{start:%Y_%m}"
    with connection.cursor() as cursor:
        cursor.execute(
            f"CREATE TABLE IF NOT EXISTS {name} PARTITION OF {table} FOR VALUES FROM (%s) TO (%s)",
            [start.isoformat(), end.isoformat()],
        )


def _active(kind: str, ident: str) -> bool:
    if kind == "landing":
        return True
    if kind == "short":
        from apps.redirect.models import ShortLink

        return ShortLink.objects.filter(slug=ident, status="active").exists()
    from apps.redirect.models import QrDestination

    return QrDestination.objects.filter(key=ident, status="active").exists()


def store(event: dict) -> bool:
    if not settings.ANALYTICS_COLLECTION or not isinstance(event, dict):
        return False
    kind = event.get("kind")
    ident = str(event.get("ident") or "")
    if kind not in {"qr", "short", "landing"} or not ident or not _active(kind, ident):
        return False
    moment = datetime.fromisoformat(event["occurred_at"])
    if timezone.is_naive(moment):
        moment = timezone.make_aware(moment, timezone.utc)
    table = "click_events" if kind == "short" else "scan_events"
    model = ClickEvent if kind == "short" else ScanEvent
    ensure_month(table, moment.date())
    fields = {
        "bucket_month": moment.date().replace(day=1),
        "owner_id": event.get("owner_id"),
        "ident": ident,
        "campaign": event.get("campaign") or "",
        "occurred_at": moment,
        "variant": event.get("variant") or "",
        "ip_token": event.get("ip_token") or "",
        "device": event.get("device") or "",
        "os_name": event.get("os_name") or "",
        "language": event.get("language") or "",
        "country": event.get("country") or "",
        "referer_host": event.get("referer_host") or "",
        "source": event.get("source") or "",
        "consent": bool(event.get("consent")),
        "visitor_key": event["visitor_key"],
        "dedupe_key": event["dedupe_key"],
    }
    if kind != "short":
        fields["code_id"] = event.get("code_id") or None
        fields["folder_id"] = event.get("folder_id")
        fields["subject"] = event.get("subject") or "qr"
    try:
        with transaction.atomic():
            model.objects.create(**fields)
    except IntegrityError:
        return False
    _alert(event)
    if kind == "qr":
        _hook_scan(event)
    return True


def _hook_scan(event: dict) -> None:
    try:
        from apps.api.hooks import publish

        publish(
            event.get("owner_id"),
            "scan.created",
            {
                "ident": event.get("ident") or "",
                "at": event.get("occurred_at") or "",
                "device": event.get("device") or "",
                "country": event.get("country") or "",
            },
        )
    except Exception:
        return


def _alert(event: dict) -> None:
    try:
        from apps.analytics.notify import maybe_alert

        maybe_alert(event.get("owner_id"))
    except Exception:
        return


def note_showcase() -> None:
    if not settings.SHOWCASE_COUNTER:
        return
    day = timezone.now().date()
    row, created = ShowcaseDay.objects.get_or_create(day=day, defaults={"hits": 1})
    if not created:
        ShowcaseDay.objects.filter(pk=row.pk).update(hits=F("hits") + 1)


def rollup(day: date | None = None) -> int:
    target = day or timezone.now().date()
    written = 0
    for model, subject in ((ScanEvent, None), (ClickEvent, "short")):
        rows = model.objects.filter(occurred_at__date=target)
        idents = rows.values_list("ident", flat=True).distinct()
        for ident in idents:
            group = rows.filter(ident=ident)
            first = group.first()
            if first is None:
                continue
            hours = [0] * 24
            devices: dict[str, int] = {}
            countries: dict[str, int] = {}
            sources: dict[str, int] = {}
            for item in group:
                hours[item.occurred_at.hour] += 1
                if item.device:
                    devices[item.device] = devices.get(item.device, 0) + 1
                if item.country:
                    countries[item.country] = countries.get(item.country, 0) + 1
                if item.source:
                    sources[item.source] = sources.get(item.source, 0) + 1
            label = subject or getattr(first, "subject", "qr")
            ScanAggregate.objects.update_or_create(
                owner_id=first.owner_id,
                subject=label,
                ident=ident,
                day=target,
                defaults={
                    "total": group.count(),
                    "unique_count": group.values("visitor_key").distinct().count(),
                    "hours": hours,
                    "devices": devices,
                    "countries": countries,
                    "sources": sources,
                },
            )
            written += 1
    return written


def purge_raw() -> int:
    days = int(settings.SCAN_RETENTION_DAYS)
    if days <= 0:
        return 0
    cutoff = timezone.now() - timedelta(days=days)
    scans, _ = ScanEvent.objects.filter(occurred_at__lt=cutoff).delete()
    clicks, _ = ClickEvent.objects.filter(occurred_at__lt=cutoff).delete()
    agg_days = int(settings.AGGREGATE_RETENTION_DAYS)
    if agg_days > 0:
        agg_cutoff = timezone.now().date() - timedelta(days=agg_days)
        ScanAggregate.objects.filter(day__lt=agg_cutoff).delete()
    return scans + clicks


def save_fix(owner_id, ident: str, lat, lng) -> GpsFix | None:
    if not settings.ANALYTICS_COLLECTION:
        return None
    return GpsFix.objects.create(
        owner_id=owner_id,
        ident=ident[:64],
        lat=lat,
        lng=lng,
        occurred_at=timezone.now(),
        consent=True,
    )
