"""Request id, security headers, rate limit, access log, and error hook."""

from __future__ import annotations

import logging
import re
import uuid

from django.conf import settings
from django.utils.deprecation import MiddlewareMixin

from infrastructure.errors import error_response
from infrastructure.logging import request_id_var
from infrastructure.metrics import increment
from infrastructure.ratelimit import client_identity, get_store, match_rule, parse_rules

logger = logging.getLogger("qr.access")
error_logger = logging.getLogger("qr.errors")

_REQUEST_ID = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def log_path(path: str) -> str:
    if path.startswith("/r/"):
        return "/r/<key>"
    return path


def normalize_request_id(header: str | None) -> str:
    if header and _REQUEST_ID.fullmatch(header):
        return header
    return uuid.uuid4().hex


class CharsetHeaderMiddleware:
    """Drop quotes around charset so strict HTTP parsers keep the connection in sync.

    WhiteNoise emits ``charset="utf-8"``. Node's client parser treats the quote as
    an illegal header character and then reads the body as the next response.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        content_type = response.get("Content-Type", "")
        if 'charset="' in content_type:
            response["Content-Type"] = re.sub(
                r'charset="([A-Za-z0-9._-]+)"',
                r"charset=\1",
                content_type,
            )
        return response


class LocalePreferenceMiddleware:
    """Remember ?lang= so later pages stay on the chosen language."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        lang = (request.GET.get("lang") or "").lower()
        if lang in {"ru", "en"}:
            response.set_cookie(
                "qr_lang",
                lang,
                max_age=60 * 60 * 24 * 365,
                samesite="Lax",
                secure=request.is_secure(),
                httponly=False,
            )
        return response


class RequestIdMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request_id = normalize_request_id(request.headers.get("X-Request-ID"))
        request.request_id = request_id
        token = request_id_var.set(request_id)
        try:
            response = self.get_response(request)
        finally:
            request_id_var.reset(token)
        response["X-Request-ID"] = request_id
        return response


class SecurityHeadersMiddleware:
    """CSP, HSTS, nosniff, Referrer-Policy, and the iframe policy.

    Embed paths stay empty until a later phase. The default is deny.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.setdefault("X-Content-Type-Options", "nosniff")
        response.setdefault("Referrer-Policy", settings.REFERRER_POLICY)
        response["Content-Security-Policy"] = self._csp(request)
        if self._embed_allowed(request.path):
            if "X-Frame-Options" in response:
                del response["X-Frame-Options"]
        else:
            response["X-Frame-Options"] = "DENY"
        if settings.ENABLE_HSTS and request.is_secure():
            response["Strict-Transport-Security"] = (
                f"max-age={settings.HSTS_SECONDS}; includeSubDomains"
            )
        if self._noindex(request.path):
            response["X-Robots-Tag"] = "noindex, nofollow"
        return response

    def _embed_allowed(self, path: str) -> bool:
        if settings.FRAME_ANCESTORS == "'none'":
            return False
        return any(path.startswith(prefix) for prefix in settings.EMBED_FRAME_PATHS)

    def _csp(self, request) -> str:
        policy = settings.CONTENT_SECURITY_POLICY
        ancestors = "'none'"
        if self._embed_allowed(request.path):
            ancestors = settings.FRAME_ANCESTORS
        if "frame-ancestors" in policy:
            return re.sub(r"frame-ancestors [^;]*", f"frame-ancestors {ancestors}", policy)
        return policy.rstrip("; ") + f"; frame-ancestors {ancestors}"

    @staticmethod
    def _noindex(path: str) -> bool:
        if not settings.PUBLIC_INDEX:
            return True
        return (
            path == "/app"
            or path.startswith("/app/")
            or path.startswith("/r/")
            or path.startswith("/s/")
            or path.startswith("/p/")
            or path.startswith("/e/")
            or path.startswith("/status/")
            or path.startswith("/report/")
            or path.startswith("/n/")
            or path.startswith("/api/")
            or path == "/metrics"
        )


class RateLimitMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        rules = parse_rules(settings.RATELIMIT_RULES)
        rule = match_rule(request.path, rules)
        if rule is None:
            return self.get_response(request)
        identity = client_identity(request)
        count, retry_after = get_store().incr(f"{rule.name}:{identity}", rule.window_seconds)
        if count <= rule.limit:
            response = self.get_response(request)
            response["X-RateLimit-Limit"] = str(rule.limit)
            return response
        logger.info(
            "rate_limited",
            extra={
                "event": "rate_limited",
                "method": request.method,
                "path": log_path(request.path),
                "status": 429,
            },
        )
        increment("rate_limited_total")
        response = error_response(request, 429)
        response["Retry-After"] = str(retry_after)
        return response


class AccessLogMiddleware:
    """Log the method, path, and status. Never the query string or the body."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        logger.info(
            "http_request",
            extra={
                "event": "http",
                "method": request.method,
                "path": log_path(request.path),
                "status": response.status_code,
            },
        )
        increment("http_requests_total")
        if response.status_code >= 500:
            increment("errors_total")
        return response


class ErrorHookMiddleware(MiddlewareMixin):
    """Count and log unhandled errors by type. The client never sees the exception text."""

    def process_exception(self, request, exception):
        increment("errors_total")
        error_logger.error(
            "unhandled_error",
            extra={
                "event": "error",
                "error_type": type(exception).__name__,
                "path": log_path(request.path),
            },
        )
        return None
