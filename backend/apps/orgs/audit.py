"""Audit rows. Sensitive values are dropped before insert."""

from __future__ import annotations

BLOCKED = (
    "password",
    "payload",
    "secret",
    "token",
    "wifi",
    "vcard",
    "totp",
    "recovery",
    "authorization",
    "cookie",
)


def scrub(meta) -> dict:
    if not isinstance(meta, dict):
        return {}
    clean = {}
    for key, value in meta.items():
        lowered = str(key).lower()
        if any(word in lowered for word in BLOCKED):
            continue
        if isinstance(value, str):
            if len(value) > 120:
                continue
            upper = value.upper()
            if upper.startswith("WIFI:") or upper.startswith("BEGIN:VCARD"):
                continue
        if isinstance(value, (str, int, bool)) or value is None:
            clean[str(key)[:40]] = value
    return clean


def record(organization, actor, action: str, object_type: str, object_id: str, meta=None) -> None:
    from apps.orgs.models import AuditLog

    if organization is None:
        return
    AuditLog.objects.create(
        organization=organization,
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        action=action[:64],
        object_type=object_type[:32],
        object_id=str(object_id)[:64],
        meta=scrub(meta or {}),
    )
