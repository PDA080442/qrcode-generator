"""Webhook fan-out. The default transport records deliveries and does not call the network.

HTTP is selected with WEBHOOK_TRANSPORT=http. Redirects are not followed.
The signed body is the scrubbed event, never a password or a code payload.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import urllib.error
import urllib.request
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from apps.api.models import WebhookDelivery, WebhookEndpoint
from apps.orgs.audit import scrub
from apps.redirect.safety import check_url
from infrastructure.secretbox import open_box, seal

EVENTS = ("scan.created", "code.created")
_SENT: list[dict] = []
_FAILS = 0


def fail_next(times: int) -> None:
    global _FAILS
    _FAILS = max(0, int(times))


def sent() -> list[dict]:
    return list(_SENT)


def clear_sent() -> None:
    _SENT.clear()


def sign(secret: str, body: bytes, stamp: str) -> str:
    mac = hmac.new(secret.encode(), stamp.encode() + b"." + body, hashlib.sha256).hexdigest()
    return "sha256=" + mac


def save_endpoint(user, url: str, events: list, organization_id):
    cleaned = [str(item) for item in events]
    if not cleaned or any(item not in EVENTS for item in cleaned):
        return "events"
    try:
        check_url(url)
    except ValueError as exc:
        return exc.args[0] if exc.args else "scheme"
    if len(url) > 300:
        return "url"
    org = None
    if organization_id:
        from apps.orgs.access import gate

        org, problem = gate(user, int(organization_id), "member")
        if problem:
            return "forbidden" if problem == "forbidden" else "missing"
    secret = "whsec_" + secrets.token_urlsafe(24)
    row = WebhookEndpoint.objects.create(
        owner=user,
        organization=org,
        url=url,
        events=cleaned,
        secret_seal=seal(secret),
    )
    if org is not None:
        from apps.orgs.audit import record

        record(org, user, "webhook.create", "webhook", str(row.pk), {})
    return row, secret


def pause_endpoint(user, hook_id: int) -> str:
    row = WebhookEndpoint.objects.filter(owner=user, pk=hook_id, active=True).first()
    if row is None:
        return "missing"
    row.active = False
    row.save(update_fields=["active"])
    return "ok"


def publish(owner_id, event: str, data: dict) -> None:
    if owner_id is None or event not in EVENTS:
        return
    body = scrub(data)
    body["event"] = event
    now = timezone.now()
    rows = WebhookEndpoint.objects.filter(owner_id=owner_id, active=True)
    for endpoint in rows:
        if event not in (endpoint.events or []):
            continue
        delivery = WebhookDelivery.objects.create(
            endpoint=endpoint,
            event=event,
            body=body,
            next_at=now,
        )
        if settings.QUEUE_BACKEND == "inline":
            dispatch_one(delivery)


def dispatch_due() -> int:
    now = timezone.now()
    sent_count = 0
    pending = WebhookDelivery.objects.filter(status="pending", next_at__lte=now).order_by("id")
    for delivery in pending:
        dispatch_one(delivery)
        sent_count += 1
    return sent_count


def dispatch_one(delivery: WebhookDelivery) -> None:
    delivery.attempt += 1
    raw = json.dumps(delivery.body, sort_keys=True, ensure_ascii=False).encode()
    stamp = timezone.now().isoformat()
    try:
        secret = open_box(delivery.endpoint.secret_seal)
    except ValueError:
        secret = ""
    headers = {
        "Content-Type": "application/json",
        "X-QR-Timestamp": stamp,
        "X-QR-Signature": sign(secret, raw, stamp),
        "X-QR-Event": delivery.event,
    }
    code = _post(delivery.endpoint.url, raw, headers)
    delivery.response_code = code if 0 <= code <= 599 else 0
    if 200 <= code < 300:
        delivery.status = "delivered"
    elif delivery.attempt >= int(settings.WEBHOOK_MAX_ATTEMPTS):
        delivery.status = "failed"
    else:
        delivery.status = "pending"
        delivery.next_at = timezone.now() + timedelta(seconds=2**delivery.attempt)
    delivery.save()


def _post(url: str, body: bytes, headers: dict) -> int:
    try:
        check_url(url)
    except ValueError:
        return 0
    if settings.WEBHOOK_TRANSPORT != "http":
        return _memory(url, body, headers)
    return _http(url, body, headers)


def _memory(url: str, body: bytes, headers: dict) -> int:
    global _FAILS
    _SENT.append({"url": url, "body": body, "headers": dict(headers)})
    if _FAILS > 0:
        _FAILS -= 1
        return 500
    return 204


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _http(url: str, body: bytes, headers: dict) -> int:
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(request, timeout=3) as response:
            return int(response.status)
    except urllib.error.HTTPError as exc:
        return int(exc.code)
    except Exception:
        return 0
