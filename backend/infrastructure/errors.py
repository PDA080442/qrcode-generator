"""Single error envelope for API responses and middleware."""

from __future__ import annotations

from django.http import JsonResponse

from infrastructure.messages import locale_from_request, translate

ERROR_KEYS = {
    400: "errors.bad_request",
    404: "errors.not_found",
    422: "errors.validation",
    429: "errors.rate_limited",
    500: "errors.internal",
}

ERROR_CODES = {
    400: "bad_request",
    404: "not_found",
    422: "validation_error",
    429: "rate_limited",
    500: "internal_error",
}


def error_payload(request, status: int, fields: dict | None = None, message_key: str | None = None):
    key = message_key or ERROR_KEYS.get(status, "errors.internal")
    code = ERROR_CODES.get(status, "internal_error")
    if status == 422:
        code = "validation_error"
    return {
        "code": code,
        "message": translate(locale_from_request(request), key),
        "fields": fields or {},
        "request_id": getattr(request, "request_id", "-"),
    }


def error_response(
    request, status: int, fields: dict | None = None, message_key: str | None = None
):
    response = JsonResponse(
        error_payload(request, status, fields=fields, message_key=message_key),
        status=status,
        json_dumps_params={"ensure_ascii": False},
    )
    return response
