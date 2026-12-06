"""Template context for server-rendered pages. OD-04 is provisional."""

from django.conf import settings

from infrastructure.messages import locale_from_request


def pages(request):
    return {
        "locale": locale_from_request(request),
        "contact_email": settings.PROJECT_CONTACT_EMAIL,
    }
