"""Cabinet queries. Every change checks the object role first."""

from __future__ import annotations

import json

from django.db.models import Q

from apps.codes.access import allows, role_for
from apps.codes.models import CodeGrant, DesignTemplate, Folder, QrCode, Tag
from apps.codes.privacy import cloud_allowed

STYLE_LIMIT = 20000
PAYLOAD_LIMIT = 4096


def _style_ok(style) -> bool:
    if not isinstance(style, dict):
        return False
    try:
        raw = json.dumps(style)
    except TypeError:
        return False
    return len(raw) <= STYLE_LIMIT


def visible(user):
    from apps.orgs.models import Membership

    org_ids = Membership.objects.filter(user=user, status="active").values("organization_id")
    return QrCode.objects.filter(
        Q(owner=user) | Q(grants__user=user) | Q(organization_id__in=org_ids)
    ).distinct()


def list_codes(user, query: str, kind: str, folder: str, tag: str, status: str):
    rows = visible(user)
    if query:
        rows = rows.filter(
            Q(title__icontains=query[:80])
            | Q(payload__icontains=query[:80])
            | Q(tags__name__icontains=query[:80])
        )
    if kind:
        rows = rows.filter(kind=kind[:32])
    if folder:
        try:
            rows = rows.filter(folder_id=int(folder))
        except (TypeError, ValueError):
            return rows.none()
    if tag:
        rows = rows.filter(tags__name=tag[:40])
    if status in {"active", "archived"}:
        rows = rows.filter(status=status)
    return rows.select_related("destination").order_by("-updated_at")[:200]


def summary(user, code: QrCode) -> dict:
    return {
        "id": str(code.id),
        "title": code.title,
        "kind": code.kind,
        "status": code.status,
        "folder": code.folder_id,
        "tags": list(code.tags.values_list("name", flat=True)),
        "role": role_for(user, code),
        "mode": code.mode,
        "updated": code.updated_at.isoformat(),
    }


def detail(user, code: QrCode) -> dict:
    from apps.redirect.service import dynamic_public

    body = summary(user, code)
    body["payload"] = code.payload
    body["ecc"] = code.ecc
    body["version"] = code.version
    body["style"] = code.style
    if code.mode == "dynamic":
        body.update(dynamic_public(code))
    return body


def create_code(
    user, title: str, kind: str, payload: str, ecc: str, version: int, style, folder_id
):
    if not cloud_allowed(kind, payload):
        return "private"
    if ecc not in {"L", "M", "Q", "H"}:
        return "ecc"
    if not 0 <= version <= 40:
        return "version"
    if not title.strip() or len(title) > 120 or len(payload) > PAYLOAD_LIMIT:
        return "fields"
    if not _style_ok(style or {}):
        return "style"
    folder = None
    if folder_id:
        from apps.orgs.access import folder_access

        state, folder = folder_access(user, folder_id)
        if state != "ok":
            return "forbidden" if state == "forbidden" else "folder"
    code = QrCode.objects.create(
        owner=user,
        organization_id=folder.organization_id if folder else None,
        folder=folder,
        title=title.strip(),
        kind=kind,
        mode="static",
        payload=payload,
        ecc=ecc or "M",
        version=version,
        style=style or {},
    )
    if folder is not None and folder.organization_id:
        from apps.orgs.audit import record

        record(folder.organization, user, "code.create", "code", str(code.id), {})
    return code


def update_design(user, code: QrCode, changes: dict) -> str:
    if not allows(user, code, "editor"):
        return "forbidden"
    if "payload" in changes or "kind" in changes or "mode" in changes:
        return "static"
    if "title" in changes:
        title = str(changes["title"]).strip()
        if not title or len(title) > 120:
            return "fields"
        code.title = title
    if "style" in changes:
        from apps.orgs.access import style_locked

        if style_locked(user, code):
            return "forbidden"
        if not _style_ok(changes["style"]):
            return "style"
        code.style = changes["style"]
    if "status" in changes:
        if changes["status"] not in {"active", "archived"}:
            return "fields"
        if not allows(user, code, "owner"):
            return "forbidden"
        code.status = changes["status"]
    if "folder" in changes:
        folder_id = changes["folder"]
        if folder_id in {None, ""}:
            code.folder = None
        else:
            from apps.orgs.access import folder_access

            state, folder = folder_access(user, int(folder_id))
            if state != "ok":
                return "forbidden" if state == "forbidden" else "folder"
            code.folder = folder
            code.organization_id = folder.organization_id
    if "tags" in changes:
        names = [str(name)[:40] for name in changes["tags"] if str(name).strip()]
        tags = []
        for name in names:
            tag, _created = Tag.objects.get_or_create(owner=code.owner, name=name)
            tags.append(tag)
        code.tags.set(tags)
    code.save()
    return "ok"


def clone_code(user, code: QrCode):
    if not allows(user, code, "editor"):
        return None
    copy = QrCode.objects.create(
        owner=user,
        organization_id=code.organization_id,
        folder=code.folder,
        title=f"{code.title[:110]} (2)",
        kind=code.kind,
        mode="static",
        payload=code.payload,
        ecc=code.ecc,
        version=code.version,
        style=code.style,
        status="active",
    )
    return copy


def bulk(user, ids: list, action: str, folder_id, tag_name: str) -> str:
    unique = list(dict.fromkeys(str(item) for item in ids))
    codes = list(QrCode.objects.filter(id__in=unique))
    if len(codes) != len(unique):
        return "missing"
    minimum = "owner" if action in {"delete", "archive", "restore"} else "editor"
    if any(not allows(user, code, minimum) for code in codes):
        return "forbidden"
    if action == "delete":
        QrCode.objects.filter(id__in=unique).delete()
        return "ok"
    if action == "archive":
        QrCode.objects.filter(id__in=ids).update(status="archived")
        return "ok"
    if action == "restore":
        QrCode.objects.filter(id__in=ids).update(status="active")
        return "ok"
    if action == "clone":
        for code in codes:
            clone_code(user, code)
        return "ok"
    if action == "move":
        folder = Folder.objects.filter(owner=user, pk=folder_id).first()
        if folder is None:
            return "folder"
        if any(code.owner_id != user.id for code in codes):
            return "forbidden"
        QrCode.objects.filter(id__in=ids).update(folder=folder)
        return "ok"
    if action == "tag":
        name = (tag_name or "").strip()[:40]
        if not name:
            return "fields"
        for code in codes:
            if code.owner_id != user.id:
                return "forbidden"
            tag, _created = Tag.objects.get_or_create(owner=user, name=name)
            code.tags.add(tag)
        return "ok"
    return "fields"


def save_template(user, name: str, style) -> str:
    if not name.strip() or len(name) > 80 or not _style_ok(style):
        return "fields"
    DesignTemplate.objects.create(owner=user, name=name.strip(), style=style)
    return "ok"


def grant(owner, code: QrCode, email: str, role: str) -> str:
    if not allows(owner, code, "owner"):
        return "forbidden"
    if role not in {"editor", "viewer"}:
        return "fields"
    from apps.accounts.models import User

    other = User.objects.filter(email__iexact=email, status="active").first()
    if other is None or other.id == owner.id:
        return "fields"
    CodeGrant.objects.update_or_create(code=code, user=other, defaults={"role": role})
    return "ok"
