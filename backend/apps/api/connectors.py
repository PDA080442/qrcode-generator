"""Named connectors. Tokens are sealed. Nothing is sent to the platforms.

Meta and Google Ads stay stubs until the legal review in phase 12.
The other names are adapters with a local check and no outbound call.
Missing platform accounts do not break the build: the check does not need a key
to report that a stub will not deliver.
"""

from __future__ import annotations

from apps.api.models import IntegrationAccount
from infrastructure.secretbox import open_box, seal

# mode is adapter or stub. outbound stays false for every kind in this phase.
KINDS = {
    "zapier": "adapter",
    "hubspot": "adapter",
    "make": "adapter",
    "workato": "adapter",
    "sheets": "adapter",
    "slack": "adapter",
    "canva": "adapter",
    "meta": "stub",
    "ads": "stub",
}


def catalog() -> list[dict]:
    return [
        {"kind": name, "mode": mode, "outbound": False, "legalHold": mode == "stub"}
        for name, mode in KINDS.items()
    ]


def save_account(user, kind: str, name: str, token: str, organization_id):
    if kind not in KINDS:
        return "kind"
    label = (name or "").strip()
    if not label or len(label) > 80:
        return "name"
    if token and (not isinstance(token, str) or len(token) > 400):
        return "token"
    org = None
    if organization_id:
        from apps.orgs.access import gate

        org, problem = gate(user, int(organization_id), "member")
        if problem:
            return "forbidden" if problem == "forbidden" else "missing"
    sealed = seal(token) if token else ""
    row = IntegrationAccount.objects.create(
        owner=user,
        organization=org,
        kind=kind,
        name=label,
        token_seal=sealed,
        status="stub" if KINDS[kind] == "stub" else "saved",
    )
    if org is not None:
        from apps.orgs.audit import record

        record(org, user, "integration.save", "integration", str(row.pk), {"kind": kind})
    return row


def check_account(user, item_id: int) -> dict | str:
    row = IntegrationAccount.objects.filter(owner=user, pk=item_id).first()
    if row is None or row.kind not in KINDS:
        return "missing"
    mode = KINDS[row.kind]
    if mode == "stub":
        row.status = "stub"
        row.save(update_fields=["status"])
        return {"ok": True, "delivered": False, "mode": "stub"}
    if not row.token_seal:
        return "token"
    try:
        open_box(row.token_seal)
    except ValueError:
        return "token"
    row.status = "checked"
    row.save(update_fields=["status"])
    return {"ok": True, "delivered": False, "mode": "adapter"}


def present(row: IntegrationAccount) -> dict:
    return {
        "id": row.pk,
        "kind": row.kind,
        "name": row.name,
        "mode": KINDS.get(row.kind, "adapter"),
        "status": row.status,
        "outbound": False,
    }
