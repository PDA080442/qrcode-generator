"""Programmatic operations. They reuse the cabinet and redirect services.

A key is an extra gate in front of the same role checks. Responses omit
passwords. Dynamic addresses still go through the SSRF check.
"""

from __future__ import annotations

from apps.analytics.report import summary
from apps.codes.cabinet import create_code, detail, list_codes, update_design, visible
from apps.orgs.access import gate
from apps.orgs.models import Project
from apps.orgs.services import add_project
from apps.redirect.models import LandingPage, ShortLink
from apps.redirect.service import (
    change_destination,
    create_dynamic,
    create_landing,
    create_short,
)


def present(user, code) -> dict:
    body = detail(user, code)
    public = {
        "id": body["id"],
        "title": body["title"],
        "kind": body["kind"],
        "mode": body["mode"],
        "status": body["status"],
    }
    if code.mode == "dynamic":
        public.update(
            {
                "link": code.payload,
                "key": body.get("key", ""),
                "destination": body.get("destination", ""),
                "expiresAt": body.get("expiresAt", ""),
                "hasPassword": bool(body.get("hasPassword")),
                "linkStatus": body.get("linkStatus", ""),
            }
        )
    else:
        public["payload"] = body.get("payload", "")
    return public


def make_code(user, request, spec: dict, organization_id=None):
    mode = spec.get("mode") or "static"
    style = spec.get("style") or {}
    folder = spec.get("folder")
    if mode == "dynamic":
        created = create_dynamic(
            user,
            request,
            spec.get("title") or "",
            spec.get("kind") or "url",
            spec.get("destination") or "",
            spec.get("ecc") or "M",
            0,
            style,
            folder,
            spec.get("password") or "",
            spec.get("expiresAt") or "",
        )
    elif mode == "static":
        created = create_code(
            user,
            spec.get("title") or "",
            spec.get("kind") or "",
            spec.get("payload") or "",
            spec.get("ecc") or "M",
            0,
            style,
            folder,
        )
    else:
        return "mode"
    if isinstance(created, str):
        return created
    stamped = _stamp(user, created, organization_id)
    if stamped:
        return stamped
    _created(user, created)
    return present(user, created)


def _stamp(user, code, organization_id):
    if not organization_id:
        return ""
    if code.organization_id and code.organization_id != organization_id:
        code.delete()
        return "forbidden"
    if code.organization_id:
        return ""
    org, problem = gate(user, organization_id, "member")
    if problem:
        code.delete()
        return "forbidden" if problem == "forbidden" else "missing"
    code.organization_id = org.id
    code.save(update_fields=["organization"])
    return ""


def fetch_code(user, code_id: str):
    code = visible(user).filter(pk=code_id).first()
    if code is None:
        return "missing"
    return present(user, code)


def patch_code(user, code_id: str, changes: dict):
    code = visible(user).filter(pk=code_id).first()
    if code is None:
        return "missing"
    allowed = {key: changes[key] for key in ("title", "status") if key in changes}
    if not allowed:
        return "fields"
    result = update_design(user, code, allowed)
    if result != "ok":
        return result
    code.refresh_from_db()
    return present(user, code)


def set_destination(user, code_id: str, changes: dict):
    code = visible(user).filter(pk=code_id).first()
    if code is None:
        return "missing"
    result = change_destination(user, code, changes)
    if result != "ok":
        return result
    code.refresh_from_db()
    return present(user, code)


def list_public(user) -> list[dict]:
    return [present(user, code) for code in list_codes(user, "", "", "", "", "")]


def make_link(user, spec: dict):
    created = create_short(
        user,
        spec.get("slug") or "",
        spec.get("url") or "",
        spec.get("utm"),
        spec.get("password") or "",
        spec.get("rules"),
        spec.get("expiresAt") or "",
    )
    if isinstance(created, str):
        return created
    return {
        "slug": created.slug,
        "status": created.status,
        "expiresAt": created.expires_at.isoformat() if created.expires_at else "",
        "hasPassword": bool(created.password_hash),
    }


def list_links(user) -> list[dict]:
    rows = ShortLink.objects.filter(owner=user).order_by("-created_at")[:200]
    return [
        {
            "slug": row.slug,
            "status": row.status,
            "expiresAt": row.expires_at.isoformat() if row.expires_at else "",
            "hasPassword": bool(row.password_hash),
        }
        for row in rows
    ]


def list_projects(user, organization_id: int):
    org, problem = gate(user, organization_id, "observer")
    if problem:
        return problem
    rows = Project.objects.filter(organization=org).order_by("name")
    return [{"id": row.pk, "name": row.name} for row in rows]


def make_project(user, organization_id: int, name: str):
    org, problem = gate(user, organization_id, "member")
    if problem:
        return problem
    created = add_project(user, org, name)
    if isinstance(created, str):
        return created
    return {"id": created.pk, "name": created.name}


def stats(user, start: str, end: str) -> dict:
    return summary(user.id, start, end, "", 0, "")


def make_landing(user, spec: dict):
    created = create_landing(
        user,
        spec.get("title") or "",
        spec.get("kind") or "",
        spec.get("slug") or "",
        spec.get("blocks") or [],
    )
    if isinstance(created, str):
        return created
    return {"id": created.pk, "slug": created.slug, "status": created.status, "noindex": True}


def list_landings(user) -> list[dict]:
    rows = LandingPage.objects.filter(owner=user).order_by("-created_at")[:200]
    return [
        {"id": row.pk, "slug": row.slug, "kind": row.kind, "status": row.status, "noindex": True}
        for row in rows
    ]


def _created(user, code) -> None:
    try:
        from apps.api.hooks import publish

        publish(
            user.id,
            "code.created",
            {"id": str(code.id), "mode": code.mode, "kind": code.kind},
        )
    except Exception:
        return
