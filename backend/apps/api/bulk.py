"""CSV bulk. The row limit is BULK_ROW_LIMIT (OD-33). Zero means it is not set.

Every accepted row uses the same design. The error report names the row and
the error code, not the cell text. The archive is a ZIP of SVG files.
"""

from __future__ import annotations

import csv
import io
import json
import zipfile

from django.conf import settings

from apps.codes.cabinet import create_code
from apps.codes.payloads import normalize_url
from apps.codes.privacy import cloud_allowed
from apps.codes.render import render_request
from infrastructure.storage import storage_from_settings

TEMPLATE = "title,kind,payload\n"


def start_job(user, csv_text: str, style):
    limit = int(settings.BULK_ROW_LIMIT)
    if limit <= 0:
        return "limit_unset"
    if not _style_ok(style):
        return "style"
    rows = _rows(csv_text)
    if isinstance(rows, str):
        return rows
    if len(rows) > limit:
        return "limit"
    from apps.api.models import BulkJob

    job = BulkJob.objects.create(owner=user, status="running", total=len(rows))
    errors: list[dict] = []
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for index, row in enumerate(rows, start=1):
            problem = _check(row)
            if problem:
                errors.append({"row": index, "error": problem})
                continue
            code = create_code(user, row["title"], "url", row["payload"], "M", 0, style or {}, None)
            if isinstance(code, str):
                errors.append({"row": index, "error": code})
                continue
            try:
                svg, _kind = render_request(
                    {
                        "kind": "url",
                        "fields": {"url": row["payload"]},
                        "format": "svg",
                        "style": style or {},
                        "ecc": "M",
                        "pixels": 256,
                    }
                )
            except ValueError:
                errors.append({"row": index, "error": "render"})
                continue
            bundle.writestr(f"row-{index}.svg", svg)
            job.done_rows = index
            job.save(update_fields=["done_rows"])
    key = f"bulk/{job.id}.zip"
    storage_from_settings().put(key, archive.getvalue(), "application/zip")
    job.archive_key = key
    job.errors = errors
    job.failed_rows = len(errors)
    job.done_rows = len(rows)
    job.status = "done"
    job.save()
    return job


def error_csv(job) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["row", "error"])
    for item in job.errors or []:
        writer.writerow([item.get("row", ""), item.get("error", "")])
    return buffer.getvalue()


def describe(job) -> dict:
    return {
        "id": str(job.id),
        "status": job.status,
        "total": job.total,
        "done": job.done_rows,
        "failed": job.failed_rows,
    }


def _rows(csv_text: str):
    if not isinstance(csv_text, str) or not csv_text.strip():
        return "fields"
    if len(csv_text) > 500_000:
        return "fields"
    try:
        reader = csv.DictReader(io.StringIO(csv_text.lstrip("\ufeff")))
    except csv.Error:
        return "fields"
    if reader.fieldnames is None:
        return "fields"
    names = [name.strip() for name in reader.fieldnames]
    if names[:3] != ["title", "kind", "payload"]:
        return "fields"
    found = []
    for raw in reader:
        found.append(
            {
                "title": (raw.get("title") or "").strip(),
                "kind": (raw.get("kind") or "").strip(),
                "payload": (raw.get("payload") or "").strip(),
            }
        )
    if not found:
        return "fields"
    return found


def _check(row: dict) -> str:
    title = row["title"]
    if not title or len(title) > 120:
        return "fields"
    if row["kind"] != "url":
        return "kind"
    if not cloud_allowed("url", row["payload"]):
        return "private"
    try:
        row["payload"] = normalize_url(row["payload"])
    except ValueError as exc:
        return exc.args[0] if exc.args else "scheme"
    return ""


def _style_ok(style) -> bool:
    if style in (None, {}):
        return True
    if not isinstance(style, dict):
        return False
    try:
        return len(json.dumps(style)) <= 20000
    except TypeError:
        return False
