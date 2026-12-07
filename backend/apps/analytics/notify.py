"""Digest and scan mail. The provider stays the OD-32 adapter. Unsubscription wins."""

from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.core import signing
from django.core.mail import send_mail
from django.utils import timezone

from apps.analytics.models import NotifyPref, ScanEvent
from infrastructure.messages import translate

_SALT = "qr-unsub"


def pref_for(user) -> NotifyPref:
    row, _created = NotifyPref.objects.get_or_create(user=user)
    return row


def unsubscribe_token(user_id: int) -> str:
    return signing.dumps({"u": user_id}, salt=_SALT)


def unsubscribe_link(user_id: int) -> str:
    path = f"/n/{unsubscribe_token(user_id)}"
    base = settings.PUBLIC_BASE_URL.strip().rstrip("/")
    return f"{base}{path}" if base else path


def user_from_token(token: str):
    from apps.accounts.models import User

    try:
        data = signing.loads(token, salt=_SALT, max_age=90 * 24 * 3600)
    except (signing.BadSignature, signing.SignatureExpired):
        return None
    return User.objects.filter(pk=data.get("u")).first()


def apply_unsubscribe(token: str) -> bool:
    user = user_from_token(token)
    if user is None:
        return False
    row = pref_for(user)
    row.digest = "off"
    row.alert_min = 0
    row.unsubscribed_at = timezone.now()
    row.save(update_fields=["digest", "alert_min", "unsubscribed_at"])
    return True


def _send(user, purpose: str, count: int) -> None:
    row = pref_for(user)
    if row.unsubscribed_at is not None:
        return
    locale = "ru"
    body = translate(locale, f"mail.{purpose}Body")
    body = body.replace("{count}", str(count)).replace("{link}", unsubscribe_link(user.pk))
    send_mail(
        translate(locale, f"mail.{purpose}Subject"),
        body,
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
        fail_silently=False,
    )


def maybe_alert(owner_id) -> None:
    if not owner_id or not settings.ANALYTICS_COLLECTION:
        return
    from apps.accounts.models import User

    user = User.objects.filter(pk=owner_id, status="active").first()
    if user is None:
        return
    row = pref_for(user)
    if row.unsubscribed_at is not None or row.alert_min <= 0:
        return
    start = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
    total = ScanEvent.objects.filter(owner_id=owner_id, occurred_at__gte=start).count()
    if total == row.alert_min:
        _send(user, "alert", total)


def send_due_digests() -> int:
    if not settings.ANALYTICS_COLLECTION:
        return 0
    sent = 0
    now = timezone.now()
    for row in NotifyPref.objects.select_related("user").filter(unsubscribed_at__isnull=True):
        if row.digest not in {"daily", "weekly"}:
            continue
        wait = timedelta(days=1 if row.digest == "daily" else 7)
        if row.last_sent is not None and now - row.last_sent < wait:
            continue
        since = now - wait
        total = ScanEvent.objects.filter(owner_id=row.user_id, occurred_at__gte=since).count()
        _send(row.user, "digest", total)
        row.last_sent = now
        row.save(update_fields=["last_sent"])
        sent += 1
    return sent
