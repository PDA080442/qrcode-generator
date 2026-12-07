"""Keep the Django admin off the default path and, in production, off the open internet."""

from __future__ import annotations

from django.conf import settings
from django.http import HttpResponse

from infrastructure.ratelimit import client_identity


class AdminGateMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        prefix = f"/{settings.DJANGO_ADMIN_PATH}/"
        if request.path.startswith(prefix):
            allowed = settings.ADMIN_ALLOWED_IPS
            if settings.DJANGO_ENV == "production" and not allowed:
                return HttpResponse(status=403)
            if allowed and client_identity(request) not in allowed:
                return HttpResponse(status=403)
        return self.get_response(request)
