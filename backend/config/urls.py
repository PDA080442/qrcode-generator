"""HTTP routes for the phase-1 skeleton.

Public paths are listed in docs/public-urls.md and docs/redirect-contract.md.
"""

from django.conf import settings
from django.contrib import admin
from django.urls import path

from apps.analytics.views import place, unsubscribe
from apps.api.adapter import api
from apps.pages import views as pages
from apps.redirect.views import (
    abuse_report,
    embed_code,
    landing_form,
    landing_page,
    redirect_key,
    short_link,
    status_page,
)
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
    path("legal/rights/", pages.rights, name="rights"),
    path("legal/cookies/", pages.cookies, name="cookies"),
    path("help/", pages.help_page, name="help"),
    path("support/", pages.support_page, name="support"),
    path("api/v1/guide/", pages.api_guide, name="api-guide"),
    path("limits/", pages.limits_page, name="limits"),
    path("errors/", pages.errors_page, name="errors"),
    path("api/v1/", api.urls),
    path("r/<str:key>", redirect_key, name="redirect-key"),
    path("r/<str:key>/place", place, name="redirect-place"),
    path("n/<str:token>", unsubscribe, name="unsubscribe"),
    path("s/<str:slug>", short_link, name="short-link"),
    path("p/<str:slug>", landing_page, name="landing-page"),
    path("p/<str:slug>/form", landing_form, name="landing-form"),
    path("e/<str:key>", embed_code, name="embed-code"),
    path("status/", status_page, name="status"),
    path("report/", abuse_report, name="abuse-report"),
    path("app/", pages.app_shell, name="app"),
    path("app/<path:asset>", pages.app_shell, name="app-asset"),
]
