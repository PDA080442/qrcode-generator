"""Data-subject routes. They read and correct an account. They do not enable collection."""

from __future__ import annotations

import json

from django.http import HttpResponse, JsonResponse
from ninja import Schema

from apps.accounts.legal import (
    consent_history,
    me_snapshot,
    note_export,
    open_request,
    set_display_name,
    set_self_consent,
)
from apps.api.auth_api import guard
from infrastructure.errors import error_response


class NameIn(Schema):
    displayName: str = ""


class ConsentIn(Schema):
    kind: str
    granted: bool = False


class AppealIn(Schema):
    note: str
    kind: str = "appeal"


def register(api) -> None:
    @api.get("/me")
    def read_me(request):
        user = guard(request)
        if isinstance(user, (HttpResponse, JsonResponse)):
            return user
        return me_snapshot(user)

    @api.get("/me/export")
    def export_me(request):
        user = guard(request)
        if isinstance(user, (HttpResponse, JsonResponse)):
            return user
        pack = me_snapshot(user)
        pack["history"] = consent_history(user)
        note_export(user)
        body = json.dumps(pack, ensure_ascii=False)
        response = HttpResponse(body, content_type="application/json")
        response["Content-Disposition"] = 'attachment; filename="me.json"'
        return response

    @api.patch("/me")
    def correct_me(request, body: NameIn):
        user = guard(request)
        if isinstance(user, (HttpResponse, JsonResponse)):
            return user
        result = set_display_name(user, body.displayName)
        if result != "ok":
            return error_response(request, 422, fields={"displayName": result})
        return me_snapshot(user)

    @api.post("/me/consents")
    def choose(request, body: ConsentIn):
        user = guard(request)
        if isinstance(user, (HttpResponse, JsonResponse)):
            return user
        result = set_self_consent(user, body.kind, body.granted)
        if result != "ok":
            return error_response(request, 422, fields={"kind": result})
        return me_snapshot(user)

    @api.post("/me/appeals")
    def appeal(request, body: AppealIn):
        user = guard(request)
        if isinstance(user, (HttpResponse, JsonResponse)):
            return user
        result = open_request(user, body.kind, body.note)
        if isinstance(result, str):
            return error_response(request, 422, fields={result: "invalid"})
        return {"ok": True, "dueAt": result.due_at.isoformat(), "kind": result.kind}
