"""Dashboard numbers and the exports that must match them."""

from __future__ import annotations

import csv
import io
import math
from datetime import datetime, timedelta

from django.conf import settings
from django.utils import timezone

from apps.analytics.models import ClickEvent, Geofence, ScanAggregate, ScanEvent, ShowcaseDay


def window(start: str, end: str) -> tuple[datetime, datetime]:
    now = timezone.now()
    finish = _parse(end) or now
    begin = _parse(start) or (finish - timedelta(days=7))
    if begin > finish:
        begin, finish = finish, begin
    return begin, finish


def _parse(value: str) -> datetime | None:
    if not value:
        return None
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        return None
    if timezone.is_naive(moment):
        moment = timezone.make_aware(moment, timezone.utc)
    return moment


def _pack(rows, owner_id, begin: datetime, finish: datetime, subjects: tuple[str, ...]) -> dict:
    hours = [0] * 24
    devices: dict[str, int] = {}
    systems: dict[str, int] = {}
    countries: dict[str, int] = {}
    sources: dict[str, int] = {}
    days: dict[str, int] = {}
    top: dict[str, int] = {}
    visitors: set[str] = set()
    for row in rows:
        visitors.add(row.visitor_key)
        hours[row.occurred_at.hour] += 1
        devices[row.device or "other"] = devices.get(row.device or "other", 0) + 1
        systems[row.os_name or "other"] = systems.get(row.os_name or "other", 0) + 1
        if row.country:
            countries[row.country] = countries.get(row.country, 0) + 1
        if row.source:
            sources[row.source] = sources.get(row.source, 0) + 1
        label = row.occurred_at.date().isoformat()
        days[label] = days.get(label, 0) + 1
        top[row.ident] = top.get(row.ident, 0) + 1
    if not rows:
        _fill_from_aggregates(
            owner_id, subjects, days, hours, devices, countries, sources, top, begin, finish
        )
    return {
        "total": len(rows) if rows else sum(days.values()),
        "unique": len(visitors) if rows else 0,
        "hours": hours,
        "devices": _ranked(devices),
        "os": _ranked(systems),
        "geo": _ranked(countries),
        "sources": _ranked(sources),
        "series": [{"day": key, "total": days[key]} for key in sorted(days)],
        "top": [
            {"ident": key, "total": top[key]} for key in sorted(top, key=top.get, reverse=True)[:10]
        ],
    }


def _fill_from_aggregates(
    owner_id, subjects, days, hours, devices, countries, sources, top, begin, finish
):
    owner_span = ScanAggregate.objects.filter(
        owner_id=owner_id,
        subject__in=subjects,
        day__gte=begin.date(),
        day__lte=finish.date(),
    )
    for item in owner_span:
        days[item.day.isoformat()] = days.get(item.day.isoformat(), 0) + item.total
        for index, value in enumerate(item.hours or []):
            if index < 24:
                hours[index] += int(value)
        for name, value in (item.devices or {}).items():
            devices[name] = devices.get(name, 0) + int(value)
        for name, value in (item.countries or {}).items():
            countries[name] = countries.get(name, 0) + int(value)
        for name, value in (item.sources or {}).items():
            sources[name] = sources.get(name, 0) + int(value)
        top[item.ident] = top.get(item.ident, 0) + item.total


def _ranked(counts: dict[str, int]) -> list[dict]:
    return [
        {"name": key, "total": counts[key]} for key in sorted(counts, key=counts.get, reverse=True)
    ]


def _filtered(model, owner_id, begin, finish, ident: str, folder: int, campaign: str):
    rows = model.objects.filter(owner_id=owner_id, occurred_at__gte=begin, occurred_at__lte=finish)
    if ident:
        rows = rows.filter(ident=ident[:64])
    if folder and hasattr(model, "folder_id"):
        rows = rows.filter(folder_id=folder)
    if campaign:
        rows = rows.filter(campaign=campaign[:80])
    return list(rows)


def summary(owner_id, start: str, end: str, ident: str, folder: int, campaign: str) -> dict:
    begin, finish = window(start, end)
    scans = _filtered(ScanEvent, owner_id, begin, finish, ident, folder, campaign)
    clicks = _filtered(ClickEvent, owner_id, begin, finish, ident, 0, campaign)
    scan_pack = _pack(scans, owner_id, begin, finish, ("qr", "landing"))
    click_pack = _pack(clicks, owner_id, begin, finish, ("short",))
    # Unique counts for a raw set are the visitor keys. Aggregates add totals only.
    if scans:
        scan_pack["unique"] = len({row.visitor_key for row in scans})
        scan_pack["total"] = len(scans)
    if clicks:
        click_pack["unique"] = len({row.visitor_key for row in clicks})
        click_pack["total"] = len(clicks)
    showcase = 0
    for row in ShowcaseDay.objects.filter(day__gte=begin.date(), day__lte=finish.date()):
        showcase += row.hits
    return {
        "collection": bool(settings.ANALYTICS_COLLECTION),
        "method": "daily-hash",
        "retentionDays": int(settings.SCAN_RETENTION_DAYS),
        "ipMode": settings.SCAN_IP_MODE,
        "scans": scan_pack,
        "clicks": click_pack,
        "showcase": showcase,
    }


def csv_bytes(body: dict) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["section", "name", "total", "unique"])
    writer.writerow(["scans", "", body["scans"]["total"], body["scans"]["unique"]])
    writer.writerow(["clicks", "", body["clicks"]["total"], body["clicks"]["unique"]])
    writer.writerow(["showcase", "", body["showcase"], ""])
    for section, key in (("device", "devices"), ("geo", "geo"), ("source", "sources")):
        for item in body["scans"][key]:
            writer.writerow([section, item["name"], item["total"], ""])
    for item in body["scans"]["series"]:
        writer.writerow(["day", item["day"], item["total"], ""])
    return buffer.getvalue().encode("utf-8")


def pdf_bytes(body: dict) -> bytes:
    lines = [
        f"scans {body['scans']['total']}",
        f"unique {body['scans']['unique']}",
        f"clicks {body['clicks']['total']}",
        f"click-unique {body['clicks']['unique']}",
        f"showcase {body['showcase']}",
    ]
    return _pdf(lines)


def _pdf(lines: list[str]) -> bytes:
    commands = ["BT", "/F1 12 Tf"]
    y_pos = 800
    for line in lines:
        text = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        commands.append(f"1 0 0 1 48 {y_pos} Tm ({text}) Tj")
        y_pos -= 18
    commands.append("ET")
    stream = "\n".join(commands).encode("latin-1", "replace")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Count 1 /Kids [3 0 R] >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length "
        + str(len(stream)).encode("ascii")
        + b" >>\nstream\n"
        + stream
        + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    chunks = [b"%PDF-1.4\n"]
    offsets = [0]
    for index, payload in enumerate(objects, start=1):
        offsets.append(sum(len(part) for part in chunks))
        chunks.append(f"{index} 0 obj\n".encode("ascii") + payload + b"\nendobj\n")
    xref = sum(len(part) for part in chunks)
    chunks.append(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    chunks.append(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        chunks.append(f"{offset:010d} 00000 n \n".encode("ascii"))
    chunks.append(
        f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return b"".join(chunks)


def distance_m(lat1, lng1, lat2, lng2) -> float:
    radius = 6371000
    p1, p2 = math.radians(float(lat1)), math.radians(float(lat2))
    d_lat = math.radians(float(lat2) - float(lat1))
    d_lng = math.radians(float(lng2) - float(lng1))
    arc = math.sin(d_lat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(d_lng / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(arc))


def matching_fence(ident: str, lat, lng) -> str:
    for fence in Geofence.objects.filter(ident=ident):
        if distance_m(lat, lng, fence.lat, fence.lng) <= fence.radius_m:
            return fence.url
    return ""
