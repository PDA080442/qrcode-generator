"""Template context for server-rendered pages. OD-04 is provisional."""

from django.conf import settings
from django.templatetags.static import static

from infrastructure.messages import locale_from_request


def _absolute(request, path: str) -> str:
    if settings.PUBLIC_BASE_URL:
        return settings.PUBLIC_BASE_URL.rstrip("/") + path
    return request.build_absolute_uri(path)


def pages(request):
    choice = request.COOKIES.get("qr_cookies", "")
    if choice not in {"necessary", "counters"}:
        choice = ""
    return {
        "locale": locale_from_request(request),
        "contact_email": settings.PROJECT_CONTACT_EMAIL,
        "og_image": _absolute(request, static("og.png")),
        "cookie_choice": choice,
        "payments_enabled": settings.PAYMENTS_ENABLED,
        "payment_recipient": settings.PAYMENT_RECIPIENT,
        "payment_inn": settings.PAYMENT_INN,
        "data_region": settings.DATA_REGION,
        "public_index": settings.PUBLIC_INDEX,
        "support_intake": settings.SUPPORT_INTAKE,
        "response_days": settings.SUBJECT_RESPONSE_DAYS,
    }
