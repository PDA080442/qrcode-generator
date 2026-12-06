"""Template context for server-rendered pages. OD-04 is provisional."""

from django.conf import settings
from django.templatetags.static import static

from infrastructure.messages import locale_from_request


def _absolute(request, path: str) -> str:
    if settings.PUBLIC_BASE_URL:
        return settings.PUBLIC_BASE_URL.rstrip("/") + path
    return request.build_absolute_uri(path)


def pages(request):
    return {
        "locale": locale_from_request(request),
        "contact_email": settings.PROJECT_CONTACT_EMAIL,
        "og_image": _absolute(request, static("og.png")),
    }
