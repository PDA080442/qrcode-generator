"""Outbound mail adapter (OD-32).

The provider and the From address come from the environment. Tests and CI use
the console or locmem backend and do not open a network connection.
"""

from __future__ import annotations

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.mail import send_mail

from infrastructure.messages import translate


def send_token_mail(locale: str, purpose: str, to_address: str, token: str) -> None:
    if settings.MAIL_PROVIDER == "smtp" and not getattr(settings, "EMAIL_HOST", ""):
        raise ImproperlyConfigured("EMAIL_HOST is required when MAIL_PROVIDER=smtp")
    subject = translate(locale, f"mail.{purpose}Subject")
    body = translate(locale, f"mail.{purpose}Body").replace("{token}", token)
    if settings.PUBLIC_BASE_URL:
        body = f"{body}\n{settings.PUBLIC_BASE_URL}"
    send_mail(
        subject,
        body,
        settings.DEFAULT_FROM_EMAIL,
        [to_address],
        fail_silently=False,
    )
