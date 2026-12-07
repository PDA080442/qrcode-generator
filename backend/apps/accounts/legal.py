"""Subject rights and the consent journal.

Recording a consent does not turn collection, registration, or counters on.
Those flags stay in configuration and default to off.
"""

from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from apps.accounts.models import Consent, SubjectRequest, User

CONSENT_KINDS = ("registration", "analytics", "mailing", "cookies")
SELF_KINDS = ("analytics", "mailing")
REQUEST_KINDS = ("appeal", "correction", "export")


def record_consent(user: User | None, kind: str, granted: bool, source: str) -> Consent:
    if kind not in CONSENT_KINDS:
        raise ValueError("kind")
    return Consent.objects.create(
        user=user,
        kind=kind,
        granted=bool(granted),
        source=source[:64],
    )


def latest_consents(user: User) -> dict[str, bool]:
    found: dict[str, bool] = {}
    rows = Consent.objects.filter(user=user).order_by("recorded_at", "id")
    for row in rows:
        found[row.kind] = row.granted
    return {kind: found.get(kind, False) for kind in ("registration", "analytics", "mailing")}


def consent_history(user: User) -> list[dict]:
    rows = Consent.objects.filter(user=user).order_by("recorded_at", "id")
    return [
        {
            "kind": row.kind,
            "granted": row.granted,
            "recordedAt": row.recorded_at.isoformat(),
        }
        for row in rows
    ]


def go_live_flags() -> dict:
    return {
        "publicSignup": bool(settings.PUBLIC_SIGNUP),
        "analyticsCollection": bool(settings.ANALYTICS_COLLECTION),
        "leadsEnabled": bool(settings.LEADS_ENABLED),
        "reviewsPublished": bool(settings.REVIEWS_PUBLISHED),
        "paymentsEnabled": bool(settings.PAYMENTS_ENABLED),
        "siteCounters": bool(settings.SITE_COUNTERS),
        "dataRegion": settings.DATA_REGION,
    }


def vendor_scripts() -> list[str]:
    """Third-party counters stay unwired. A flag alone does not emit a script."""

    return []


def me_snapshot(user: User) -> dict:
    from apps.codes.models import QrCode

    codes = [
        {
            "id": str(row.id),
            "title": row.title,
            "kind": row.kind,
            "mode": row.mode,
            "status": row.status,
            "createdAt": row.created_at.isoformat(),
        }
        for row in QrCode.objects.filter(owner=user).order_by("-created_at")
    ]
    flags = go_live_flags()
    return {
        "email": user.email,
        "displayName": user.display_name,
        "status": user.status,
        "consents": latest_consents(user),
        "flags": flags,
        "responseDays": settings.SUBJECT_RESPONSE_DAYS,
        "responseDaysProvisional": True,
        "contact": settings.PROJECT_CONTACT_EMAIL,
        "deletion": {
            "dynamic": settings.ACCOUNT_DELETE_DYNAMIC,
        },
        "codes": codes,
    }


def set_display_name(user: User, raw: str) -> str:
    cleaned = " ".join(raw.split())
    if len(cleaned) > 80:
        return "length"
    user.display_name = cleaned
    user.save(update_fields=["display_name"])
    return "ok"


def set_self_consent(user: User, kind: str, granted: bool) -> str:
    if kind not in SELF_KINDS:
        return "kind"
    record_consent(user, kind, granted, "cabinet")
    return "ok"


def open_request(user: User, kind: str, note: str) -> SubjectRequest | str:
    if kind not in {"appeal", "correction"}:
        return "kind"
    detail = " ".join(note.split())
    if not detail or len(detail) > 400:
        return "note"
    due = timezone.now() + timedelta(days=settings.SUBJECT_RESPONSE_DAYS)
    return SubjectRequest.objects.create(user=user, kind=kind, detail=detail, due_at=due)


def note_export(user: User) -> None:
    SubjectRequest.objects.create(
        user=user,
        kind="export",
        status="done",
        detail="",
        due_at=timezone.now(),
    )


def release_subject(user: User) -> None:
    Consent.objects.filter(user=user).update(user=None)
    SubjectRequest.objects.filter(user=user).update(user=None, detail="")
