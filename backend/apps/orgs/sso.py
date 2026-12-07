"""SSO adapters. Only the test adapter signs a member in. OIDC and SAML stay config."""

from __future__ import annotations

from django.core import signing
from django.utils import timezone

from apps.accounts.models import User
from apps.orgs.audit import record
from apps.orgs.models import Membership, Organization

ASSERTION_SALT = "qr-sso-test"
KINDS = ("none", "test", "oidc", "saml")
PUBLIC_KEYS = ("issuer", "clientId", "metadataUrl")


def public_config(org: Organization) -> dict:
    raw = org.sso_config if isinstance(org.sso_config, dict) else {}
    return {key: str(raw.get(key, ""))[:200] for key in PUBLIC_KEYS}


def save_config(org: Organization, kind: str, config: dict) -> str:
    if kind not in KINDS:
        return "kind"
    kept = {}
    for key in PUBLIC_KEYS:
        value = config.get(key, "")
        if value:
            kept[key] = str(value)[:200]
    org.sso_kind = kind
    org.sso_config = kept
    org.save(update_fields=["sso_kind", "sso_config"])
    return "ok"


def signed_assertion(org_id: int, email: str) -> str:
    return signing.dumps({"org": org_id, "email": email.strip().lower()}, salt=ASSERTION_SALT)


def _provision(email: str) -> User:
    user = User.objects.filter(email__iexact=email).exclude(status="deleted").first()
    if user is not None:
        return user
    created = User.objects.create_user(
        email,
        None,
        status="active",
        is_active=True,
        email_verified_at=timezone.now(),
    )
    created.set_unusable_password()
    created.save(update_fields=["password"])
    return created


def complete(org: Organization, assertion: str) -> tuple[str, User | None]:
    if org.sso_kind == "none":
        return "off", None
    if org.sso_kind in {"oidc", "saml"}:
        return "unconfigured", None
    if org.sso_kind != "test":
        return "kind", None
    try:
        payload = signing.loads(assertion, salt=ASSERTION_SALT, max_age=300)
    except signing.BadSignature:
        return "assertion", None
    if payload.get("org") != org.id:
        return "assertion", None
    email = str(payload.get("email", "")).strip().lower()
    if "@" not in email or len(email) > 200:
        return "assertion", None
    user = _provision(email)
    row, created = Membership.objects.get_or_create(
        organization=org,
        email=email,
        defaults={"user": user, "role": "member", "status": "active"},
    )
    if not created and row.status != "active":
        row.user = user
        row.status = "active"
        row.token_hash = ""
        row.save(update_fields=["user", "status", "token_hash"])
    elif row.user_id is None:
        row.user = user
        row.save(update_fields=["user"])
    record(org, user, "sso.join", "membership", str(row.pk), {"created": created})
    return "ok", user
