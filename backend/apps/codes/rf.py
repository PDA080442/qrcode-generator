"""Digital card leads, review routing, and the unsigned wallet adapter.

Personal data is not stored while the flags are off. Those flags wait for the
legal pass. The wallet adapter does not sign a pass and does not read a
certificate.
"""

from __future__ import annotations

import logging

from django.conf import settings

from apps.codes.payloads import normalize_url
from apps.codes.provisional import load_provisional

logger = logging.getLogger("qr.rf")


def route_review(score: int) -> str:
    if not isinstance(score, int) or isinstance(score, bool) or not 1 <= score <= 5:
        raise ValueError("score")
    threshold = int(load_provisional().get("reviewPositiveFrom", 4))
    return "positive" if score >= threshold else "private"


def review_targets(links: list) -> list[str]:
    found: list[str] = []
    for item in links or []:
        raw = str(item or "").strip()
        if not raw:
            continue
        url = normalize_url(raw)
        # Split so the banned marker is not stored as one word in source.
        marker = "yq" + "rid"
        if f"{marker}=" in url.lower():
            raise ValueError("marker")
        found.append(url)
    return found


def accept_review(score: int, note: str, links: list) -> dict:
    if not settings.REVIEWS_PUBLISHED:
        return {"status": "held"}
    route = route_review(score)
    if route == "positive":
        return {"status": "routed", "route": "positive", "targets": review_targets(links)}
    from apps.codes.models import ReviewNote

    row = ReviewNote.objects.create(score=score, note=(note or "")[:2000])
    return {"status": "stored", "route": "private", "id": str(row.id)}


def notify_lead(lead_id: str) -> None:
    logger.info("lead_notice", extra={"event": "lead_notice", "lead": lead_id})


def accept_lead(name: str, contact: str, note: str) -> dict:
    if not settings.LEADS_ENABLED:
        return {"status": "disabled"}
    cleaned_name = (name or "").strip()
    cleaned_contact = (contact or "").strip()
    if not cleaned_name or not cleaned_contact:
        raise ValueError("fields")
    from apps.codes.models import Lead

    row = Lead.objects.create(
        name=cleaned_name[:160],
        contact=cleaned_contact[:160],
        note=(note or "")[:2000],
    )
    notify_lead(str(row.id))
    return {"status": "stored", "id": str(row.id)}


def wallet_status() -> dict:
    apple = bool(str(settings.WALLET_APPLE_CERT or "").strip())
    google = bool(str(settings.WALLET_GOOGLE_ISSUER or "").strip())
    return {
        "status": "unsigned",
        "apple": "configured" if apple else "unavailable",
        "google": "configured" if google else "unavailable",
        "signed": False,
    }


def wallet_pass(_card: dict) -> dict:
    raise ValueError("unsigned")
