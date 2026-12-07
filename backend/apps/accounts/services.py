"""Registration, login, reset, invites, and account deletion.

PUBLIC_SIGNUP defaults to false. People arrive through a staff invite until
the policy phase opens self-signup.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.password_validation import validate_password
from django.contrib.sessions.models import Session
from django.core.exceptions import ValidationError
from django.core.signing import BadSignature, SignatureExpired, dumps, loads
from django.utils import timezone

from apps.accounts.models import (
    LoginAttempt,
    OneTimeToken,
    RefreshToken,
    SessionRecord,
    User,
)
from apps.codes.models import Asset, DesignTemplate, Folder, QrCode, Tag
from infrastructure.mailer import send_token_mail
from infrastructure.storage import storage_from_settings

TOKEN_HOURS = {"confirm": 24, "reset": 1, "invite": 72}
ACCESS_SALT = "qr-access"
REFRESH_SALT = "qr-refresh"


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _issue(purpose: str, email: str, user: User | None) -> str:
    raw = secrets.token_urlsafe(32)
    OneTimeToken.objects.create(
        user=user,
        email=email,
        purpose=purpose,
        token_hash=hash_token(raw),
        expires_at=timezone.now() + timedelta(hours=TOKEN_HOURS[purpose]),
    )
    return raw


def _consume(purpose: str, raw: str) -> OneTimeToken | None:
    if not raw:
        return None
    row = OneTimeToken.objects.filter(purpose=purpose, token_hash=hash_token(raw)).first()
    if row is None or row.used_at is not None or row.expires_at <= timezone.now():
        return None
    row.used_at = timezone.now()
    row.save(update_fields=["used_at"])
    return row


def check_password_rules(password: str, user: User | None = None) -> bool:
    try:
        validate_password(password, user)
    except ValidationError:
        return False
    return True


def locked(email: str) -> bool:
    limit = settings.AUTH_ATTEMPT_LIMIT
    if limit < 1:
        return False
    row = LoginAttempt.objects.filter(email=email).first()
    if row is None:
        return False
    window = timedelta(seconds=settings.AUTH_ATTEMPT_WINDOW)
    if timezone.now() - row.window_started >= window:
        return False
    return row.failures >= limit


def note_failure(email: str) -> None:
    if settings.AUTH_ATTEMPT_LIMIT < 1:
        return
    now = timezone.now()
    window = timedelta(seconds=settings.AUTH_ATTEMPT_WINDOW)
    row, _created = LoginAttempt.objects.get_or_create(
        email=email,
        defaults={"failures": 0, "window_started": now},
    )
    if now - row.window_started >= window:
        row.failures = 0
        row.window_started = now
    row.failures += 1
    row.save(update_fields=["failures", "window_started"])


def clear_failures(email: str) -> None:
    LoginAttempt.objects.filter(email=email).delete()


def register_public(email: str, password: str, locale: str, consents: dict | None = None) -> str:
    if not settings.PUBLIC_SIGNUP:
        return "closed"
    agreed = consents or {}
    if agreed.get("registration") is not True:
        return "consent"
    if User.objects.filter(email__iexact=email, status="deleted").exists():
        return "email"
    if User.objects.filter(email__iexact=email).exists():
        return "email"
    if not check_password_rules(password):
        return "password"
    user = User.objects.create_user(email, password, status="pending", is_active=False)
    from apps.accounts.legal import record_consent

    record_consent(user, "registration", True, "register")
    record_consent(user, "analytics", bool(agreed.get("analytics")), "register")
    record_consent(user, "mailing", bool(agreed.get("mailing")), "register")
    token = _issue("confirm", user.email, user)
    send_token_mail(locale, "confirm", user.email, token)
    return "ok"


def confirm_email(raw: str) -> bool:
    row = _consume("confirm", raw)
    if row is None or row.user_id is None:
        return False
    user = row.user
    user.status = "active"
    user.is_active = True
    user.email_verified_at = timezone.now()
    user.save(update_fields=["status", "is_active", "email_verified_at"])
    return True


def invite(email: str, locale: str, staff: User) -> str:
    if not staff.is_staff or not staff.is_active:
        return "forbidden"
    if User.objects.filter(email__iexact=email).exclude(status="deleted").exists():
        return "email"
    token = _issue("invite", email, None)
    send_token_mail(locale, "invite", email, token)
    return "ok"


def accept_invite(raw: str, password: str) -> str:
    row = _consume("invite", raw)
    if row is None or not row.email:
        return "token"
    if not check_password_rules(password):
        return "password"
    if User.objects.filter(email__iexact=row.email).exclude(status="deleted").exists():
        return "email"
    User.objects.create_user(
        row.email,
        password,
        status="active",
        is_active=True,
        email_verified_at=timezone.now(),
    )
    return "ok"


def request_reset(email: str, locale: str) -> None:
    user = User.objects.filter(email__iexact=email, status="active", is_active=True).first()
    if user is None:
        return
    token = _issue("reset", user.email, user)
    send_token_mail(locale, "reset", user.email, token)


def confirm_reset(raw: str, password: str) -> str:
    row = _consume("reset", raw)
    if row is None or row.user_id is None:
        return "token"
    user = row.user
    if not check_password_rules(password, user):
        return "password"
    user.set_password(password)
    user.save(update_fields=["password"])
    revoke_all(user)
    return "ok"


def authenticate_email(email: str, password: str) -> User | None:
    user = User.objects.filter(email__iexact=email, status="active", is_active=True).first()
    if user is None:
        return None
    found = authenticate(username=user.email, password=password)
    return found if isinstance(found, User) else None


def start_cookie_session(request, user: User) -> None:
    login(request, user)
    request.session.save()
    SessionRecord.objects.create(user=user, session_key=request.session.session_key)


def end_cookie_session(request) -> None:
    key = request.session.session_key
    if key:
        SessionRecord.objects.filter(session_key=key, revoked_at__isnull=True).update(
            revoked_at=timezone.now()
        )
    logout(request)


def revoke_all(user: User) -> None:
    now = timezone.now()
    records = list(SessionRecord.objects.filter(user=user, revoked_at__isnull=True))
    SessionRecord.objects.filter(user=user, revoked_at__isnull=True).update(revoked_at=now)
    Session.objects.filter(session_key__in=[row.session_key for row in records]).delete()
    RefreshToken.objects.filter(user=user, revoked_at__isnull=True).update(revoked_at=now)


def cookie_user(request) -> User | None:
    found = getattr(request, "user", None)
    if not isinstance(found, User) or not found.is_authenticated:
        return None
    if found.status != "active" or not found.is_active:
        return None
    key = request.session.session_key
    if not key:
        return None
    live = SessionRecord.objects.filter(
        user=found, session_key=key, revoked_at__isnull=True
    ).exists()
    return found if live else None


def issue_jwt(user: User) -> dict:
    refresh_raw = secrets.token_urlsafe(32)
    RefreshToken.objects.create(
        user=user,
        token_hash=hash_token(refresh_raw),
        expires_at=timezone.now() + timedelta(seconds=settings.AUTH_REFRESH_SECONDS),
    )
    access = dumps({"uid": user.pk}, salt=ACCESS_SALT)
    refresh = dumps({"uid": user.pk, "jti": refresh_raw}, salt=REFRESH_SALT)
    return {"access": access, "refresh": refresh}


def user_from_access(header: str) -> User | None:
    if not header.startswith("Bearer "):
        return None
    try:
        data = loads(header[7:], salt=ACCESS_SALT, max_age=settings.AUTH_ACCESS_SECONDS)
    except (BadSignature, SignatureExpired):
        return None
    user = User.objects.filter(pk=data.get("uid"), status="active", is_active=True).first()
    return user


def rotate_refresh(raw: str) -> dict | None:
    try:
        data = loads(raw, salt=REFRESH_SALT, max_age=settings.AUTH_REFRESH_SECONDS)
    except (BadSignature, SignatureExpired):
        return None
    jti = str(data.get("jti", ""))
    row = RefreshToken.objects.filter(token_hash=hash_token(jti), revoked_at__isnull=True).first()
    if row is None or row.expires_at <= timezone.now():
        return None
    user = row.user
    if user.status != "active" or not user.is_active:
        return None
    row.revoked_at = timezone.now()
    row.save(update_fields=["revoked_at"])
    return issue_jwt(user)


def revoke_refresh(raw: str) -> bool:
    try:
        data = loads(raw, salt=REFRESH_SALT, max_age=settings.AUTH_REFRESH_SECONDS)
    except (BadSignature, SignatureExpired):
        return False
    updated = RefreshToken.objects.filter(
        token_hash=hash_token(str(data.get("jti", ""))),
        revoked_at__isnull=True,
    ).update(revoked_at=timezone.now())
    return bool(updated)


def deletion_notes() -> dict:
    return {
        "removes": ["codes", "files", "folders", "templates", "sessions"],
        "dynamic": settings.ACCOUNT_DELETE_DYNAMIC,
    }


def delete_account(user: User, password: str) -> str:
    if authenticate_email(user.email, password) is None:
        return "password"
    from apps.redirect.service import release_owner

    release_owner(user)
    for asset in Asset.objects.filter(owner=user):
        try:
            storage_from_settings().delete(asset.storage_key)
        except FileNotFoundError:
            pass
        asset.delete()
    QrCode.objects.filter(owner=user).delete()
    from apps.codes.models import CodeGrant

    CodeGrant.objects.filter(user=user).delete()
    Folder.objects.filter(owner=user).delete()
    Tag.objects.filter(owner=user).delete()
    DesignTemplate.objects.filter(owner=user).delete()
    OneTimeToken.objects.filter(user=user).delete()
    from apps.accounts.legal import release_subject

    release_subject(user)
    revoke_all(user)
    LoginAttempt.objects.filter(email__iexact=user.email).delete()
    user.email = f"deleted-{user.pk}@invalid"
    user.username = f"deleted{user.pk}"
    user.status = "deleted"
    user.is_active = False
    user.deleted_at = timezone.now()
    user.set_unusable_password()
    user.save()
    return "ok"
