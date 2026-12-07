"""Session and invite routes. Self-signup returns 403 while PUBLIC_SIGNUP is off."""

from __future__ import annotations

from hmac import compare_digest

from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.middleware.csrf import get_token
from ninja import Schema

from apps.accounts.services import (
    accept_invite,
    authenticate_email,
    clear_failures,
    confirm_email,
    confirm_reset,
    cookie_user,
    delete_account,
    deletion_notes,
    end_cookie_session,
    invite,
    issue_jwt,
    locked,
    note_failure,
    register_public,
    request_reset,
    revoke_all,
    revoke_refresh,
    rotate_refresh,
    start_cookie_session,
    user_from_access,
)
from infrastructure.errors import error_response
from infrastructure.messages import locale_from_request


class ConsentChoice(Schema):
    registration: bool = False
    analytics: bool = False
    mailing: bool = False


class Credentials(Schema):
    email: str
    password: str


class RegisterIn(Schema):
    email: str
    password: str
    consents: ConsentChoice | None = None


class TokenIn(Schema):
    token: str
    password: str = ""


class EmailIn(Schema):
    email: str


class RefreshIn(Schema):
    refresh: str = ""


class TotpIn(Schema):
    ticket: str = ""
    code: str = ""


class SsoIn(Schema):
    organization: int
    assertion: str = ""


class DeleteIn(Schema):
    password: str
    acknowledge: bool = False


def csrf_ok(request) -> bool:
    if settings.SESSION_MODE != "cookie":
        return True
    cookie = request.COOKIES.get(settings.CSRF_COOKIE_NAME, "")
    header = request.headers.get("X-CSRFToken", "")
    if not cookie or not header:
        return False
    return compare_digest(cookie, header)


def actor(request):
    if settings.SESSION_MODE == "jwt":
        return user_from_access(request.headers.get("Authorization", ""))
    return cookie_user(request)


def guard(request):
    if request.method not in {"GET", "HEAD", "OPTIONS"} and not csrf_ok(request):
        return error_response(request, 403)
    user = actor(request)
    if user is None:
        return error_response(request, 401)
    return user


def _profile(user) -> dict:
    return {
        "authenticated": True,
        "email": user.email,
        "staff": user.is_staff,
        "publicSignup": settings.PUBLIC_SIGNUP,
        "sessionMode": settings.SESSION_MODE,
        "mfaEnabled": bool(user.totp_enabled),
    }


def register(api) -> None:
    @api.get("/auth/session")
    def session(request):
        get_token(request)
        user = actor(request)
        if user is None:
            return {
                "authenticated": False,
                "publicSignup": settings.PUBLIC_SIGNUP,
                "sessionMode": settings.SESSION_MODE,
            }
        return _profile(user)

    @api.post("/auth/register")
    def sign_up(request, body: RegisterIn):
        if not settings.PUBLIC_SIGNUP:
            return error_response(
                request,
                403,
                message_key="errors.signup_closed",
                code="signup_closed",
            )
        if not csrf_ok(request):
            return error_response(request, 403)
        chosen = body.consents
        consents = {
            "registration": bool(chosen and chosen.registration),
            "analytics": bool(chosen and chosen.analytics),
            "mailing": bool(chosen and chosen.mailing),
        }
        result = register_public(
            body.email,
            body.password,
            locale_from_request(request),
            consents,
        )
        if result == "consent":
            return error_response(
                request,
                422,
                message_key="errors.consent_required",
                code="consent_required",
                fields={"registration": "required"},
            )
        if result == "password":
            return error_response(request, 422, fields={"password": "invalid"})
        if result == "email":
            return error_response(request, 422, fields={"email": "invalid"})
        return {"ok": True}

    @api.post("/auth/login")
    def sign_in(request, body: Credentials):
        if not csrf_ok(request):
            return error_response(request, 403)
        email = body.email.strip().lower()
        if locked(email):
            response = error_response(request, 429)
            response["Retry-After"] = str(settings.AUTH_ATTEMPT_WINDOW)
            return response
        user = authenticate_email(email, body.password)
        if user is None:
            note_failure(email)
            return error_response(request, 401, fields={"credentials": "invalid"})
        clear_failures(email)
        if user.totp_enabled:
            from apps.accounts.totp import issue_ticket

            return {"authenticated": False, "mfa": True, "ticket": issue_ticket(user)}
        if settings.SESSION_MODE == "jwt":
            return {**_profile(user), **issue_jwt(user)}
        start_cookie_session(request, user)
        return _profile(user)

    @api.post("/auth/login/totp")
    def second_factor(request, body: TotpIn):
        if not csrf_ok(request):
            return error_response(request, 403)
        from apps.accounts.totp import consume_second_factor

        user = consume_second_factor(body.ticket, body.code)
        if user is None:
            return error_response(request, 401, fields={"code": "invalid"})
        if settings.SESSION_MODE == "jwt":
            return {**_profile(user), **issue_jwt(user)}
        start_cookie_session(request, user)
        return _profile(user)

    @api.post("/auth/totp/start")
    def totp_start(request):
        user = guard(request)
        if isinstance(user, HttpResponse):
            return user
        from apps.accounts.totp import begin_setup

        return {"secret": begin_setup(user)}

    @api.post("/auth/totp/confirm")
    def totp_confirm(request, body: TotpIn):
        user = guard(request)
        if isinstance(user, HttpResponse):
            return user
        from apps.accounts.totp import confirm_setup
        from apps.orgs.audit import record
        from apps.orgs.models import Membership

        codes = confirm_setup(user, body.code)
        if codes is None:
            return error_response(request, 422, fields={"code": "invalid"})
        for row in Membership.objects.filter(user=user, status="active"):
            record(row.organization, user, "totp.on", "user", str(user.pk), {})
        return {"recovery": codes}

    @api.post("/auth/totp/disable")
    def totp_disable(request, body: TotpIn):
        user = guard(request)
        if isinstance(user, HttpResponse):
            return user
        from apps.accounts.totp import disable

        if not disable(user, body.code):
            return error_response(request, 422, fields={"code": "invalid"})
        return {"ok": True}

    @api.post("/auth/sso")
    def sso_enter(request, body: SsoIn):
        if not csrf_ok(request):
            return error_response(request, 403)
        from apps.accounts.totp import issue_ticket
        from apps.orgs.models import Organization
        from apps.orgs.sso import complete

        org = Organization.objects.filter(pk=body.organization).first()
        if org is None:
            return error_response(request, 404)
        status, user = complete(org, body.assertion)
        if user is None:
            return error_response(request, 422, fields={"sso": status})
        if user.totp_enabled:
            return {"authenticated": False, "mfa": True, "ticket": issue_ticket(user)}
        if settings.SESSION_MODE == "jwt":
            return {**_profile(user), **issue_jwt(user)}
        start_cookie_session(request, user)
        return _profile(user)

    @api.post("/auth/logout")
    def sign_out(request, body: RefreshIn | None = None):
        if settings.SESSION_MODE == "jwt":
            refresh = body.refresh if body else ""
            if refresh:
                revoke_refresh(refresh)
            return {"ok": True}
        if not csrf_ok(request):
            return error_response(request, 403)
        end_cookie_session(request)
        return {"ok": True}

    @api.post("/auth/revoke")
    def revoke(request):
        user = guard(request)
        if isinstance(user, HttpResponse):
            return user
        revoke_all(user)
        if settings.SESSION_MODE == "cookie":
            end_cookie_session(request)
        return {"ok": True}

    @api.post("/auth/confirm")
    def confirm(request, body: TokenIn):
        if not confirm_email(body.token):
            return error_response(request, 422, fields={"token": "invalid"})
        return {"ok": True}

    @api.post("/auth/password-reset")
    def reset(request, body: EmailIn):
        if not csrf_ok(request):
            return error_response(request, 403)
        if locked(body.email.strip().lower()):
            response = error_response(request, 429)
            response["Retry-After"] = str(settings.AUTH_ATTEMPT_WINDOW)
            return response
        request_reset(body.email, locale_from_request(request))
        return {"ok": True}

    @api.post("/auth/password-reset/confirm")
    def reset_confirm(request, body: TokenIn):
        result = confirm_reset(body.token, body.password)
        if result != "ok":
            return error_response(request, 422, fields={result: "invalid"})
        return {"ok": True}

    @api.post("/auth/invites")
    def send_invite(request, body: EmailIn):
        user = guard(request)
        if isinstance(user, HttpResponse):
            return user
        if not user.is_staff:
            return error_response(request, 403)
        result = invite(body.email, locale_from_request(request), user)
        if result != "ok":
            return error_response(request, 422, fields={"email": "invalid"})
        return {"ok": True}

    @api.post("/auth/invites/accept")
    def take_invite(request, body: TokenIn):
        result = accept_invite(body.token, body.password)
        if result != "ok":
            return error_response(request, 422, fields={result: "invalid"})
        return {"ok": True}

    @api.post("/auth/refresh")
    def refresh(request, body: RefreshIn):
        if settings.SESSION_MODE != "jwt":
            return error_response(request, 404)
        pair = rotate_refresh(body.refresh)
        if pair is None:
            return error_response(request, 401)
        return pair

    @api.get("/account/deletion")
    def preview(request):
        user = guard(request)
        if isinstance(user, (HttpResponse, JsonResponse)):
            return user
        return deletion_notes()

    @api.post("/account/deletion")
    def remove_account(request, body: DeleteIn):
        user = guard(request)
        if isinstance(user, (HttpResponse, JsonResponse)):
            return user
        if not body.acknowledge:
            return error_response(request, 422, fields={"confirm": "required"})
        result = delete_account(user, body.password)
        if result != "ok":
            return error_response(request, 401, fields={"password": "invalid"})
        if settings.SESSION_MODE == "cookie":
            end_cookie_session(request)
        return {"ok": True}
