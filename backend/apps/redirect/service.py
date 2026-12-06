"""Create and resolve dynamic codes, short links, landings, and domains."""

from __future__ import annotations

import ipaddress
import json
import re
import secrets
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.core import signing
from django.db.models import F
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.codes.access import allows
from apps.codes.models import QrCode
from apps.codes.privacy import cloud_allowed
from apps.redirect.cache import drop_entry, get_entry, put_entry
from apps.redirect.dns import lookup_txt
from apps.redirect.models import (
    AbuseReport,
    CustomDomain,
    DestinationRevision,
    HostBlock,
    LandingPage,
    QrDestination,
    ShortLink,
)
from apps.redirect.rules import choose
from apps.redirect.safety import BLOCKED_NAMES, BLOCKED_SUFFIXES, check_url

SLUG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{1,30}[a-z0-9])$")
HOST_LABEL = re.compile(r"[a-z0-9-]+")
UTM_KEYS = ("utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term")
RULE_KINDS = {"device", "os", "language", "geo", "time", "scans", "ab"}
LANDING_KINDS = {
    "multilink",
    "menu",
    "site",
    "files",
    "video",
    "audio",
    "coupon",
    "ticket",
    "tag",
    "app",
    "reviews",
}
GATE_SALT = "qr-gate"


def mint_key() -> str:
    alphabet = settings.REDIRECT_KEY_ALPHABET
    length = settings.REDIRECT_KEY_LENGTH
    for _attempt in range(8):
        key = "".join(secrets.choice(alphabet) for _item in range(length))
        if not QrDestination.objects.filter(key=key).exists():
            return key
    raise RuntimeError("key")


def origin_for(user, request) -> str:
    domain = (
        CustomDomain.objects.filter(owner=user, status="verified", white_label=True)
        .order_by("id")
        .first()
    )
    if domain is not None:
        return f"{settings.REDIRECT_SCHEME}://{domain.hostname}"
    base = settings.PUBLIC_BASE_URL.strip().rstrip("/")
    if base:
        return base
    if request is not None:
        return request.build_absolute_uri("/").rstrip("/")
    return ""


def public_link(user, request, key: str) -> str:
    base = origin_for(user, request)
    path = f"/r/{key}"
    return f"{base}{path}" if base else path


def _style_ok(style) -> bool:
    if style is None:
        style = {}
    if not isinstance(style, dict):
        return False
    try:
        return len(json.dumps(style)) <= 20000
    except TypeError:
        return False


def _expiry(value):
    if value in {None, ""}:
        return None
    moment = parse_datetime(str(value))
    if moment is None:
        return "bad"
    if timezone.is_naive(moment):
        moment = timezone.make_aware(moment, timezone.utc)
    return moment


def _password(value):
    if value in {None, ""}:
        return ""
    if not isinstance(value, str) or not 4 <= len(value) <= 64:
        return "bad"
    return make_password(value)


def validate_rules(rules) -> list | str:
    if not isinstance(rules, list) or len(rules) > 20:
        return "rules"
    clean = []
    for rule in rules:
        if not isinstance(rule, dict) or rule.get("kind") not in RULE_KINDS:
            return "rules"
        match = rule.get("match") if isinstance(rule.get("match"), dict) else None
        if match is None:
            return "rules"
        try:
            url = check_url(str(rule.get("url") or ""))
        except ValueError:
            return "rules"
        clean.append({"kind": rule["kind"], "match": match, "url": url})
    return clean


def _safe_map(urls: list[str]) -> dict[str, bool]:
    found: dict[str, bool] = {}
    for url in urls:
        if url in found:
            continue
        try:
            check_url(url)
            found[url] = True
        except ValueError:
            found[url] = False
    return found


def snapshot(dest: QrDestination) -> dict:
    rules = dest.rules or []
    rule_urls = [str(rule.get("url") or "") for rule in rules if isinstance(rule, dict)]
    urls = [dest.default_url, *rule_urls]
    return {
        "id": dest.pk,
        "owner_id": dest.owner_id,
        "key": dest.key,
        "status": dest.status,
        "default_url": dest.default_url,
        "password_hash": dest.password_hash,
        "expires_at": dest.expires_at.isoformat() if dest.expires_at else "",
        "rules": rules,
        "scan_count": dest.scan_count,
        "code_id": str(dest.code_id) if dest.code_id else "",
        "folder_id": dest.code.folder_id if dest.code_id and dest.code else None,
        "safe": _safe_map([url for url in urls if url]),
    }


def load_destination(key: str) -> dict | None:
    cached = get_entry(f"qr:{key}")
    if cached is not None:
        return cached
    row = QrDestination.objects.select_related("code").filter(key=key).first()
    if row is None:
        return None
    payload = snapshot(row)
    put_entry(f"qr:{key}", payload)
    return payload


def create_dynamic(
    user,
    request,
    title: str,
    kind: str,
    destination: str,
    ecc: str,
    version: int,
    style,
    folder_id,
    password: str = "",
    expires_at: str = "",
    rules=None,
):
    if not cloud_allowed(kind, destination):
        return "private"
    if ecc not in {"L", "M", "Q", "H"} or not 0 <= version <= 40:
        return "fields"
    if not title.strip() or len(title) > 120:
        return "fields"
    if not _style_ok(style):
        return "style"
    try:
        clean = check_url(destination)
    except ValueError as exc:
        return exc.args[0] if exc.args else "scheme"
    checked = validate_rules(rules or [])
    if isinstance(checked, str):
        return checked
    secret = _password(password)
    if secret == "bad":
        return "password"
    expiry = _expiry(expires_at)
    if expiry == "bad":
        return "expires"
    folder = None
    if folder_id:
        from apps.orgs.access import folder_access

        state, folder = folder_access(user, folder_id)
        if state != "ok":
            return "forbidden" if state == "forbidden" else "folder"
    key = mint_key()
    code = QrCode.objects.create(
        owner=user,
        organization_id=folder.organization_id if folder else None,
        folder=folder,
        title=title.strip(),
        kind=kind,
        mode="dynamic",
        payload=public_link(user, request, key),
        ecc=ecc,
        version=version,
        style=style or {},
    )
    dest = QrDestination.objects.create(
        owner=user,
        code=code,
        key=key,
        default_url=clean,
        password_hash=secret,
        expires_at=expiry,
        rules=checked,
    )
    DestinationRevision.objects.create(destination=dest, url=clean)
    if folder is not None and folder.organization_id:
        from apps.orgs.audit import record

        record(folder.organization, user, "code.create", "code", str(code.id), {})
    return code


def change_destination(user, code: QrCode, changes: dict) -> str:
    dest = QrDestination.objects.filter(code=code).first()
    if dest is None or code.mode != "dynamic":
        return "missing"
    if dest.status == "retired":
        return "retired"
    if "url" in changes or "rules" in changes or "password" in changes or "expiresAt" in changes:
        if not allows(user, code, "editor"):
            return "forbidden"
    if "status" in changes and not allows(user, code, "owner"):
        return "forbidden"
    if "url" in changes:
        try:
            clean = check_url(str(changes["url"]))
        except ValueError as exc:
            return exc.args[0] if exc.args else "scheme"
        dest.default_url = clean
        DestinationRevision.objects.create(destination=dest, url=clean)
    if "rules" in changes:
        checked = validate_rules(changes["rules"] or [])
        if isinstance(checked, str):
            return checked
        dest.rules = checked
    if "password" in changes:
        secret = _password(changes["password"])
        if secret == "bad":
            return "password"
        dest.password_hash = secret
    if "expiresAt" in changes:
        expiry = _expiry(changes["expiresAt"])
        if expiry == "bad":
            return "expires"
        dest.expires_at = expiry
    if "status" in changes:
        if changes["status"] not in {"active", "disabled"}:
            return "status"
        dest.status = changes["status"]
    dest.save()
    drop_entry(f"qr:{dest.key}")
    return "ok"


def dynamic_public(code: QrCode) -> dict:
    dest = QrDestination.objects.filter(code=code).first()
    if dest is None:
        return {}
    history = [
        {"url": row.url, "at": row.created_at.isoformat()}
        for row in dest.revisions.order_by("-created_at")[:20]
    ]
    return {
        "key": dest.key,
        "linkStatus": dest.status,
        "destination": dest.default_url,
        "expiresAt": dest.expires_at.isoformat() if dest.expires_at else "",
        "hasPassword": bool(dest.password_hash),
        "rules": dest.rules or [],
        "history": history,
        "scans": dest.scan_count,
    }


def preview_target(code: QrCode, ua: str, language: str, geo: str) -> dict:
    dest = QrDestination.objects.filter(code=code).first()
    if dest is None:
        return {"state": "missing", "url": ""}
    if dest.status != "active":
        return {"state": dest.status, "url": ""}
    record = snapshot(dest)
    url = choose(
        record["rules"],
        record["default_url"],
        key=dest.key,
        scan_count=dest.scan_count,
        ua=ua,
        language=language,
        geo=geo if settings.GEO_SOURCE == "header" else "",
    )
    if not record["safe"].get(url, False):
        return {"state": "blocked", "url": ""}
    return {"state": "active", "url": url}


def _slug(value: str) -> str:
    slug = value.strip().lower()
    if not SLUG_RE.fullmatch(slug):
        return ""
    return slug


def _utm(raw) -> dict | str:
    if not raw:
        return {}
    if not isinstance(raw, dict):
        return "utm"
    clean = {}
    for key in UTM_KEYS:
        if key not in raw:
            continue
        value = str(raw[key])[:80]
        if value and not re.fullmatch(r"[A-Za-z0-9._~-]{1,80}", value):
            return "utm"
        if value:
            clean[key] = value
    return clean


def with_utm(url: str, utm: dict) -> str:
    if not utm:
        return url
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    for key, value in utm.items():
        if key not in query:
            query[key] = value
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))


def create_short(user, slug: str, destination: str, utm, password: str, rules, expires_at: str):
    name = _slug(slug)
    if not name or ShortLink.objects.filter(slug=name).exists():
        return "slug"
    try:
        clean = check_url(destination)
    except ValueError as exc:
        return exc.args[0] if exc.args else "scheme"
    tags = _utm(utm)
    if isinstance(tags, str):
        return tags
    checked = validate_rules(rules or [])
    if isinstance(checked, str):
        return checked
    secret = _password(password)
    if secret == "bad":
        return "password"
    expiry = _expiry(expires_at)
    if expiry == "bad":
        return "expires"
    return ShortLink.objects.create(
        owner=user,
        slug=name,
        destination=clean,
        utm=tags,
        password_hash=secret,
        rules=checked,
        expires_at=expiry,
    )


def load_short(slug: str) -> dict | None:
    cached = get_entry(f"s:{slug}")
    if cached is not None:
        return cached
    row = ShortLink.objects.filter(slug=slug).first()
    if row is None:
        return None
    rules = row.rules or []
    rule_urls = [str(rule.get("url") or "") for rule in rules if isinstance(rule, dict)]
    urls = [row.destination, *rule_urls]
    payload = {
        "id": row.pk,
        "owner_id": row.owner_id,
        "slug": row.slug,
        "status": row.status,
        "destination": row.destination,
        "utm": row.utm or {},
        "password_hash": row.password_hash,
        "expires_at": row.expires_at.isoformat() if row.expires_at else "",
        "rules": rules,
        "click_count": row.click_count,
        "safe": _safe_map([url for url in urls if url]),
    }
    put_entry(f"s:{slug}", payload)
    return payload


def check_hostname(host: str) -> str:
    name = host.strip().lower().rstrip(".")
    if not name or len(name) > 253 or name in BLOCKED_NAMES:
        return ""
    if any(name.endswith(suffix) for suffix in BLOCKED_SUFFIXES):
        return ""
    labels = name.split(".")
    if len(labels) < 2:
        return ""
    for label in labels:
        if (
            not label
            or len(label) > 63
            or label.startswith("-")
            or label.endswith("-")
            or HOST_LABEL.fullmatch(label) is None
        ):
            return ""
    try:
        ipaddress.ip_address(name)
        return ""
    except ValueError:
        return name


def create_domain(user, hostname: str, white_label: bool):
    name = check_hostname(hostname)
    if not name or CustomDomain.objects.filter(hostname=name).exists():
        return "host"
    return CustomDomain.objects.create(
        owner=user,
        hostname=name,
        token=secrets.token_urlsafe(18),
        white_label=bool(white_label),
        status="pending",
        tls_mode="edge",
    )


def check_domain(user, domain_id: int):
    row = CustomDomain.objects.filter(owner=user, pk=domain_id).exclude(status="retired").first()
    if row is None:
        return "missing"
    proof = f"qr-verify={row.token}"
    if proof not in lookup_txt(f"_qr-verify.{row.hostname}"):
        return "pending"
    row.status = "verified"
    row.save(update_fields=["status"])
    return row


def validate_blocks(blocks) -> list | str:
    if not isinstance(blocks, list) or len(blocks) > 40:
        return "blocks"
    clean = []
    text_only = {"heading", "text", "address", "coupon", "ticket"}
    linked = {"link", "menu_item", "file", "video", "audio", "reviews"}
    for block in blocks:
        if not isinstance(block, dict):
            return "blocks"
        kind = block.get("type")
        text = str(block.get("text") or "")[:500]
        if kind in text_only:
            clean.append({"type": kind, "text": text})
            continue
        if kind in linked:
            try:
                href = check_url(str(block.get("href") or ""))
            except ValueError:
                return "blocks"
            item = {"type": kind, "text": text, "href": href}
            if kind == "menu_item":
                item["price"] = str(block.get("price") or "")[:40]
            clean.append(item)
            continue
        if kind == "app":
            try:
                ios = check_url(str(block.get("ios") or ""))
                android = check_url(str(block.get("android") or ""))
            except ValueError:
                return "blocks"
            clean.append({"type": "app", "text": text, "ios": ios, "android": android})
            continue
        return "blocks"
    return clean


def create_landing(user, title: str, kind: str, slug: str, blocks):
    if kind not in LANDING_KINDS:
        return "kind"
    name = _slug(slug)
    if not name or LandingPage.objects.filter(slug=name).exists():
        return "slug"
    if not title.strip() or len(title) > 120:
        return "fields"
    checked = validate_blocks(blocks or [])
    if isinstance(checked, str):
        return checked
    return LandingPage.objects.create(
        owner=user,
        slug=name,
        title=title.strip(),
        kind=kind,
        blocks=checked,
        status="draft",
        noindex=True,
    )


def publish_landing(user, landing_id: int, mode: str, domain_id):
    page = LandingPage.objects.filter(owner=user, pk=landing_id).exclude(status="retired").first()
    if page is None:
        return "missing"
    if mode not in {"path", "subdomain", "domain"}:
        return "publish"
    if mode == "subdomain" and not settings.LANDING_BASE_HOST.strip():
        return "host"
    domain = None
    if mode == "domain":
        domain = CustomDomain.objects.filter(owner=user, pk=domain_id, status="verified").first()
        if domain is None:
            return "domain"
    checked = validate_blocks(page.blocks or [])
    if isinstance(checked, str):
        return checked
    page.blocks = checked
    page.publish = mode
    page.domain = domain
    page.status = "published"
    page.noindex = True
    page.save()
    return page


def host_scope(request):
    host = request.get_host().split(":")[0].lower().rstrip(".")
    row = CustomDomain.objects.filter(hostname=host).first()
    if row is None:
        return None
    if row.status == "verified":
        return row.owner_id
    return "deny"


def landing_for_host(request):
    host = request.get_host().split(":")[0].lower().rstrip(".")
    base = settings.LANDING_BASE_HOST.strip().lower().rstrip(".")
    if base and host.endswith("." + base):
        slug = host[: -(len(base) + 1)]
        if slug and "." not in slug:
            return LandingPage.objects.filter(slug=slug, status="published").first()
    domain = CustomDomain.objects.filter(hostname=host, status="verified").first()
    if domain is None:
        return None
    return LandingPage.objects.filter(domain=domain, status="published").order_by("id").first()


def gate_open(request, kind: str, ident: str) -> bool:
    raw = request.COOKIES.get("qr_gate", "")
    if not raw:
        return False
    try:
        data = signing.loads(raw, salt=GATE_SALT, max_age=12 * 3600)
    except (signing.BadSignature, signing.SignatureExpired):
        return False
    return data.get("kind") == kind and data.get("id") == ident


def gate_cookie(kind: str, ident: str) -> str:
    return signing.dumps({"kind": kind, "id": ident}, salt=GATE_SALT)


def password_ok(password_hash: str, password: str) -> bool:
    if not password_hash:
        return True
    return check_password(password or "", password_hash)


def decide(record: dict, *, ua: str, language: str, geo: str, unlocked: bool, posted: str | None):
    if record["status"] == "disabled":
        return {"action": "gate", "state": "disabled"}
    if record["status"] == "retired":
        return {"action": "gate", "state": "retired"}
    if record["status"] == "expired":
        return {"action": "gate", "state": "expired"}
    if record["expires_at"]:
        moment = parse_datetime(record["expires_at"])
        if moment is not None and timezone.is_naive(moment):
            moment = timezone.make_aware(moment, timezone.utc)
        if moment is not None and timezone.now() >= moment:
            return {"action": "expire"}
    if record["password_hash"] and not unlocked:
        if posted is None:
            return {"action": "password", "status": 200}
        if not password_ok(record["password_hash"], posted):
            return {"action": "password", "status": 401}
    default = record.get("default_url") or record.get("destination") or ""
    bare = choose(
        record["rules"],
        default,
        key=record.get("key") or record.get("slug") or "",
        scan_count=record.get("scan_count", record.get("click_count", 0)),
        ua=ua,
        language=language,
        geo=geo,
    )
    if not record["safe"].get(bare, False):
        return {"action": "gate", "state": "disabled"}
    target = with_utm(bare, record.get("utm") or {})
    host = (urlsplit(target).hostname or "").lower()
    if host and HostBlock.objects.filter(host=host).exists():
        return {"action": "warning", "host": host}
    variant = "default" if bare == default else "rule"
    for rule in record["rules"]:
        if isinstance(rule, dict) and rule.get("kind") == "ab" and rule.get("url") == bare:
            variant = "ab"
    return {"action": "redirect", "url": target, "variant": variant}


def mark_expired(kind: str, ident: str) -> None:
    if kind == "qr":
        QrDestination.objects.filter(key=ident, status="active").update(status="expired")
        drop_entry(f"qr:{ident}")
    else:
        ShortLink.objects.filter(slug=ident, status="active").update(status="expired")
        drop_entry(f"s:{ident}")


def note_hit(
    kind: str, ident: str, count: bool, request=None, record=None, variant: str = ""
) -> None:
    from apps.analytics.collect import build_event, is_bot, owner_skip
    from apps.redirect.rules import language_name
    from infrastructure.metrics import increment
    from infrastructure.queue import queue_from_settings

    payload: dict = {"kind": kind, "key": ident, "count": bool(count)}
    if request is not None and is_bot(request.META.get("HTTP_USER_AGENT", "")):
        payload["count"] = False
    elif count and request is not None and record is not None and settings.ANALYTICS_COLLECTION:
        if owner_skip(request, record.get("owner_id")):
            payload["count"] = False
        else:
            enriched = dict(record)
            enriched["language"] = language_name(request.META.get("HTTP_ACCEPT_LANGUAGE", ""))
            payload["event"] = build_event(request, kind, ident, enriched, variant)
    try:
        queue_from_settings().enqueue("record_redirect", payload)
    except Exception:
        increment("redirect_queue_dropped")


def record_redirect(payload: dict) -> str:
    if not isinstance(payload, dict):
        return "ok"
    counted = bool(payload.get("count"))
    event = payload.get("event")
    if event and settings.ANALYTICS_COLLECTION:
        from apps.analytics.collect import store

        if not store(event):
            counted = False
    if not counted:
        return "ok"
    key = str(payload.get("key") or "")
    if payload.get("kind") == "short":
        ShortLink.objects.filter(slug=key).update(click_count=F("click_count") + 1)
    elif payload.get("kind") == "qr":
        QrDestination.objects.filter(key=key).update(scan_count=F("scan_count") + 1)
    return "ok"


def release_owner(user) -> None:
    keys = list(QrDestination.objects.filter(owner=user).values_list("key", flat=True))
    slugs = list(ShortLink.objects.filter(owner=user).values_list("slug", flat=True))
    if settings.ACCOUNT_DELETE_DYNAMIC == "hold":
        QrDestination.objects.filter(owner=user).update(code=None)
    else:
        QrDestination.objects.filter(owner=user).update(
            status="retired",
            default_url="",
            password_hash="",
            rules=[],
            expires_at=None,
            code=None,
        )
        ShortLink.objects.filter(owner=user).update(
            status="retired", destination="", password_hash="", rules=[], expires_at=None
        )
        LandingPage.objects.filter(owner=user).update(status="retired")
        CustomDomain.objects.filter(owner=user).update(status="retired", white_label=False)
    for key in keys:
        drop_entry(f"qr:{key}")
    for slug in slugs:
        drop_entry(f"s:{slug}")


def add_report(host: str, note: str) -> str:
    name = host.strip().lower().rstrip(".")
    if not name or len(name) > 253:
        return "host"
    AbuseReport.objects.create(host=name, note=(note or "")[:500])
    return "ok"


def block_host(host: str) -> str:
    name = host.strip().lower().rstrip(".")
    if not name or len(name) > 253:
        return "host"
    HostBlock.objects.get_or_create(host=name)
    return "ok"
