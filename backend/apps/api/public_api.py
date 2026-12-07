"""Bearer REST API. Session cookies are not accepted on these routes."""

from __future__ import annotations

import hashlib

from django.http import HttpResponse, JsonResponse
from ninja import Schema

from apps.api.access import canonical, charge, note_use, recall, remember, resolve_key, scope_allows
from apps.api.program import (
    fetch_code,
    list_landings,
    list_links,
    list_projects,
    list_public,
    make_code,
    make_landing,
    make_link,
    make_project,
    patch_code,
    set_destination,
    stats,
)
from infrastructure.errors import error_response


class CodeIn(Schema):
    title: str
    kind: str = "url"
    payload: str = ""
    mode: str = "static"
    ecc: str = "M"
    destination: str = ""
    password: str = ""
    expiresAt: str = ""
    folder: int | None = None
    style: dict | None = None


class PatchIn(Schema):
    title: str | None = None
    status: str | None = None


class DestinationIn(Schema):
    url: str | None = None
    status: str | None = None
    password: str | None = None
    expiresAt: str | None = None


class LinkIn(Schema):
    slug: str
    url: str
    password: str = ""
    expiresAt: str = ""


class ProjectIn(Schema):
    name: str


class LandingIn(Schema):
    title: str
    kind: str
    slug: str
    blocks: list | None = None


def _fail(request, key, code: str):
    if code == "missing":
        status = 404
    elif code == "forbidden":
        status = 403
    elif code == "conflict":
        status = 409
    else:
        status = 422
    note_use(key, request, status)
    return error_response(request, status, fields={"request": code})


def _bearer(request, scope: str):
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return error_response(request, 401)
    key = resolve_key(header[7:].strip())
    if key is None:
        return error_response(request, 401)
    if not scope_allows(key, scope):
        note_use(key, request, 403)
        return error_response(request, 403)
    allowed, retry = charge(key)
    if not allowed:
        note_use(key, request, 429)
        response = error_response(request, 429)
        response["Retry-After"] = str(retry)
        return response
    return key


def _idempotent(request, key, body: dict, run):
    token = request.headers.get("Idempotency-Key", "").strip()
    request_hash = hashlib.sha256(canonical(body).encode()).hexdigest()
    if token:
        prior = recall(key, token, request_hash)
        if prior == "idem":
            return _fail(request, key, "idem")
        if prior == "conflict":
            return _fail(request, key, "conflict")
        if prior is not None:
            note_use(key, request, prior.status)
            return JsonResponse(prior.response, status=prior.status, safe=False)
    result = run()
    if isinstance(result, str):
        return _fail(request, key, result)
    status = 200
    if token:
        remember(key, token, request_hash, status, result)
    note_use(key, request, status)
    return result


def register(api) -> None:
    @api.get("/rest/codes", tags=["rest"])
    def codes(request):
        key = _bearer(request, "codes:read")
        if isinstance(key, HttpResponse):
            return key
        note_use(key, request, 200)
        return list_public(key.owner)

    @api.post("/rest/codes", tags=["rest"])
    def add_code(request, body: CodeIn):
        key = _bearer(request, "codes:write")
        if isinstance(key, HttpResponse):
            return key
        spec = body.model_dump()
        return _idempotent(
            request,
            key,
            spec,
            lambda: make_code(key.owner, request, spec, key.organization_id),
        )

    @api.get("/rest/codes/{code_id}", tags=["rest"])
    def one_code(request, code_id: str):
        key = _bearer(request, "codes:read")
        if isinstance(key, HttpResponse):
            return key
        found = fetch_code(key.owner, code_id)
        if isinstance(found, str):
            return _fail(request, key, found)
        note_use(key, request, 200)
        return found

    @api.patch("/rest/codes/{code_id}", tags=["rest"])
    def edit_code(request, code_id: str, body: PatchIn):
        key = _bearer(request, "codes:write")
        if isinstance(key, HttpResponse):
            return key
        found = patch_code(key.owner, code_id, body.model_dump(exclude_unset=True))
        if isinstance(found, str):
            return _fail(request, key, found)
        note_use(key, request, 200)
        return found

    @api.post("/rest/codes/{code_id}/destination", tags=["rest"])
    def edit_destination(request, code_id: str, body: DestinationIn):
        key = _bearer(request, "codes:write")
        if isinstance(key, HttpResponse):
            return key
        found = set_destination(key.owner, code_id, body.model_dump(exclude_unset=True))
        if isinstance(found, str):
            return _fail(request, key, found)
        note_use(key, request, 200)
        return found

    @api.get("/rest/links", tags=["rest"])
    def links(request):
        key = _bearer(request, "links:read")
        if isinstance(key, HttpResponse):
            return key
        note_use(key, request, 200)
        return list_links(key.owner)

    @api.post("/rest/links", tags=["rest"])
    def add_link(request, body: LinkIn):
        key = _bearer(request, "links:write")
        if isinstance(key, HttpResponse):
            return key
        spec = body.model_dump()
        return _idempotent(request, key, spec, lambda: make_link(key.owner, spec))

    @api.get("/rest/projects", tags=["rest"])
    def projects(request, organization: int):
        key = _bearer(request, "projects:read")
        if isinstance(key, HttpResponse):
            return key
        found = list_projects(key.owner, organization)
        if isinstance(found, str):
            return _fail(request, key, found)
        note_use(key, request, 200)
        return found

    @api.post("/rest/projects", tags=["rest"])
    def add_project_route(request, organization: int, body: ProjectIn):
        key = _bearer(request, "projects:write")
        if isinstance(key, HttpResponse):
            return key
        found = make_project(key.owner, organization, body.name)
        if isinstance(found, str):
            return _fail(request, key, found)
        note_use(key, request, 200)
        return found

    @api.get("/rest/stats", tags=["rest"])
    def statistics(request, start: str = "", end: str = ""):
        key = _bearer(request, "stats:read")
        if isinstance(key, HttpResponse):
            return key
        note_use(key, request, 200)
        return stats(key.owner, start, end)

    @api.get("/rest/landings", tags=["rest"])
    def landings(request):
        key = _bearer(request, "landings:read")
        if isinstance(key, HttpResponse):
            return key
        note_use(key, request, 200)
        return list_landings(key.owner)

    @api.post("/rest/landings", tags=["rest"])
    def add_landing(request, body: LandingIn):
        key = _bearer(request, "landings:write")
        if isinstance(key, HttpResponse):
            return key
        spec = body.model_dump()
        return _idempotent(request, key, spec, lambda: make_landing(key.owner, spec))
