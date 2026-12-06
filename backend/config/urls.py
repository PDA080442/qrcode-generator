"""HTTP routes for the phase-1 skeleton.

Public paths are listed in docs/public-urls.md. The redirect contract is not frozen.
"""

from django.conf import settings
from django.contrib import admin
from django.urls import path

from apps.api.adapter import api
from apps.pages import views as pages
from apps.redirect.views import redirect_reserved
from infrastructure.health import healthz

handler404 = "apps.pages.views.not_found"
handler500 = "apps.pages.views.server_error"

urlpatterns = [
    path(f"{settings.DJANGO_ADMIN_PATH}/", admin.site.urls),
    path("healthz", healthz, name="healthz"),
    path("metrics", pages.metrics, name="metrics"),
    path("robots.txt", pages.robots, name="robots"),
    path("sitemap.xml", pages.sitemap, name="sitemap"),
    path("", pages.landing, name="landing"),
    path("legal/privacy/", pages.privacy, name="privacy"),
    path("legal/offer/", pages.offer, name="offer"),
    path("help/", pages.help_page, name="help"),
    path("api/v1/guide/", pages.api_guide, name="api-guide"),
    path("api/v1/", api.urls),
    path("r/<str:key>", redirect_reserved, name="redirect-reserved"),
    path("app/", pages.app_shell, name="app"),
    path("app/<path:asset>", pages.app_shell, name="app-asset"),
]
