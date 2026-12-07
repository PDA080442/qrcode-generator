"""API keys, scopes, per-key quotas, and idempotency.

The secret is shown once and stored as SHA-256. A key cannot grant a role
the membership does not already have. Quotas stay at zero until configured
(OD-33): zero means the quota is not applied.
"""

from __future__ import annotations

import hashlib
import json
import re
import secrets

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.api.models import ApiKey, ApiUsage, IdempotencyRecord
from apps.orgs.access import active, gate, rank_of

SCOPES = (
    "codes:read",
    "codes:write",
    "links:read",
    "links:write",
    "projects:read",
    "projects:write",
    "stats:read",
    "landings:read",
    "landings:write",
)
_IDEM = re.compile(r"^[A-Za-z0-9._-]{8,80}$")


def digest(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def issue_key(user, name: str, scopes: list, organization_id):
    cleaned = [str(item) for item in scopes]
    if not cleaned or any(item not in SCOPES for item in cleaned):
        return "scopes"
    if len(set(cleaned)) != len(cleaned):
        return "scopes"
    label = (name or "").strip()
    if not label or len(label) > 80:
        return "name"
    org = None
    if organization_id:
        org, problem = gate(user, int(organization_id), "observer")
        if problem:
            return "forbidden" if problem == "forbidden" else "missing"
        row = active(user, org)
        writes = any(item.endswith(":write") for item in cleaned)
        if writes and (row is None or rank_of(row.role) < rank_of("member")):
            return "forbidden"
    raw = "qr_" + secrets.token_urlsafe(24)
    key = ApiKey.objects.create(
        owner=user,
        organization=org,
        name=label,
        prefix=raw[:12],
        key_hash=digest(raw),
        scopes=cleaned,
    )
    _note_org(user, org, "api_key.create", str(key.id))
    return key, raw


def revoke_key(user, key_id: str) -> str:
    key = ApiKey.objects.filter(owner=user, pk=key_id, revoked_at__isnull=True).first()
    if key is None:
        return "missing"
    key.revoked_at = timezone.now()
    key.save(update_fields=["revoked_at"])
    _note_org(user, key.organization, "api_key.revoke", str(key.id))
    return "ok"


def resolve_key(raw: str) -> ApiKey | None:
    if not isinstance(raw, str) or not raw.startswith("qr_") or len(raw) < 16:
        return None
    return (
        ApiKey.objects.filter(key_hash=digest(raw), revoked_at__isnull=True)
        .select_related("owner", "organization")
        .first()
    )


def scope_allows(key: ApiKey, scope: str) -> bool:
    if scope not in (key.scopes or []):
        return False
    if not scope.endswith(":write") or key.organization_id is None:
        return True
    row = active(key.owner, key.organization)
    if row is None or rank_of(row.role) < rank_of("member"):
        return False
    return True


def note_use(key: ApiKey, request, status: int) -> None:
    ApiUsage.objects.create(
        key=key,
        method=request.method[:8],
        path=request.path[:180],
        status=status,
    )
    key.last_used_at = timezone.now()
    key.save(update_fields=["last_used_at"])


def charge(key: ApiKey) -> tuple[bool, int]:
    from django.conf import settings

    from infrastructure.ratelimit import get_store

    limit = int(settings.API_RATE_LIMIT)
    if limit <= 0:
        return True, 0
    window = int(settings.API_RATE_WINDOW)
    count, retry = get_store().incr(f"api-key:{key.id}", window)
    return count <= limit, retry


def canonical(body: dict) -> str:
    return json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def recall(key: ApiKey, token: str, request_hash: str):
    if not _IDEM.match(token or ""):
        return "idem"
    row = IdempotencyRecord.objects.filter(key=key, token=token).first()
    if row is None:
        return None
    if row.request_hash != request_hash:
        return "conflict"
    return row


def remember(key: ApiKey, token: str, request_hash: str, status: int, response: dict) -> None:
    if not _IDEM.match(token or ""):
        return
    try:
        with transaction.atomic():
            IdempotencyRecord.objects.create(
                key=key,
                token=token,
                request_hash=request_hash,
                status=status,
                response=response,
            )
    except IntegrityError:
        return


def _note_org(user, org, action: str, object_id: str) -> None:
    if org is None:
        return
    from apps.orgs.audit import record

    record(org, user, action, "api_key", object_id, {})
