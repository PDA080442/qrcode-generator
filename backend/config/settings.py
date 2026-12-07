"""Environment-only settings.

Nothing here pins a public domain, a cloud vendor, or an open product decision.
See docs/provisional-decisions.md.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from infrastructure.logging import build_logging_config

BASE_DIR = Path(__file__).resolve().parent.parent

if "pytest" in sys.modules:
    os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-not-a-secret")
    os.environ.setdefault("DJANGO_ENV", "test")
    os.environ.setdefault("DJANGO_DEBUG", "false")
    os.environ.setdefault("ALLOWED_HOSTS", "localhost,127.0.0.1,testserver")
    os.environ.setdefault("POSTGRES_DB", "qr")
    os.environ.setdefault("POSTGRES_USER", "qr")
    os.environ.setdefault("POSTGRES_PASSWORD", "qr")
    os.environ.setdefault("POSTGRES_HOST", "127.0.0.1")
    os.environ.setdefault("POSTGRES_PORT", "5432")
    os.environ.setdefault("RATELIMIT_RULES", "{}")
    os.environ.setdefault("RATELIMIT_BACKEND", "memory")
    os.environ.setdefault("STORAGE_BACKEND", "local")
    os.environ.setdefault("QUEUE_BACKEND", "inline")
    os.environ.setdefault("TRUST_PROXY", "false")
    os.environ.setdefault("ENABLE_HSTS", "false")


def _flag(name: str, default: str = "false") -> bool:
    return os.environ.get(name, default).strip().lower() in {"1", "true", "yes", "on"}


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ImproperlyConfigured(f"{name} is required")
    return value


def _csv(name: str) -> list[str]:
    return [item.strip() for item in os.environ.get(name, "").split(",") if item.strip()]


def _read_version() -> str:
    override = os.environ.get("APP_VERSION", "").strip()
    if override:
        return override
    for candidate in (BASE_DIR / "VERSION", BASE_DIR.parent / "VERSION"):
        if candidate.is_file():
            return candidate.read_text(encoding="utf-8").strip()
    return "0.0.0"


DJANGO_ENV = os.environ.get("DJANGO_ENV", "local").strip().lower()
DEBUG = _flag("DJANGO_DEBUG", "false")
SECRET_KEY = _required("DJANGO_SECRET_KEY")
ALLOWED_HOSTS = _csv("ALLOWED_HOSTS")

if not ALLOWED_HOSTS or ALLOWED_HOSTS == ["*"]:
    raise ImproperlyConfigured("ALLOWED_HOSTS must list explicit hosts")

if DJANGO_ENV == "production":
    if DEBUG:
        raise ImproperlyConfigured("DJANGO_DEBUG must be false when DJANGO_ENV=production")
    if len(SECRET_KEY) < 32 or SECRET_KEY.startswith("test-"):
        raise ImproperlyConfigured("DJANGO_SECRET_KEY is not acceptable for production")

APP_VERSION = _read_version()
BUILD_NUMBER = os.environ.get("BUILD_NUMBER", "0").strip() or "0"
PROJECT_CONTACT_EMAIL = os.environ.get("PROJECT_CONTACT_EMAIL", "").strip()
PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "").strip().rstrip("/")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "apps.accounts",
    "apps.codes",
    "apps.redirect",
    "apps.analytics",
    "apps.orgs",
    "apps.api",
    "apps.pages",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "infrastructure.middleware.CharsetHeaderMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "infrastructure.middleware.RequestIdMiddleware",
    "infrastructure.admin_gate.AdminGateMiddleware",
    "infrastructure.middleware.LocalePreferenceMiddleware",
    "infrastructure.middleware.SecurityHeadersMiddleware",
    "infrastructure.middleware.RateLimitMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "infrastructure.middleware.ErrorHookMiddleware",
    "infrastructure.middleware.AccessLogMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.pages.context.pages",
            ],
        },
    }
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": _required("POSTGRES_DB"),
        "USER": _required("POSTGRES_USER"),
        "PASSWORD": _required("POSTGRES_PASSWORD"),
        "HOST": _required("POSTGRES_HOST"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432").strip() or "5432",
        "CONN_MAX_AGE": 0
        if DJANGO_ENV == "test"
        else int(os.environ.get("POSTGRES_CONN_MAX_AGE", "60")),
    }
}

AUTH_USER_MODEL = "accounts.User"
PUBLIC_SIGNUP = _flag("PUBLIC_SIGNUP", "false")
SESSION_MODE = os.environ.get("SESSION_MODE", "cookie").strip().lower()
if SESSION_MODE not in {"cookie", "jwt"}:
    raise ImproperlyConfigured("SESSION_MODE must be cookie or jwt")
AUTH_ATTEMPT_LIMIT = int(os.environ.get("AUTH_ATTEMPT_LIMIT", "5"))
AUTH_ATTEMPT_WINDOW = int(os.environ.get("AUTH_ATTEMPT_WINDOW", "900"))
AUTH_MIN_PASSWORD_LENGTH = int(os.environ.get("AUTH_MIN_PASSWORD_LENGTH", "12"))
if AUTH_MIN_PASSWORD_LENGTH < 8:
    raise ImproperlyConfigured("AUTH_MIN_PASSWORD_LENGTH must be at least 8")
AUTH_ACCESS_SECONDS = int(os.environ.get("AUTH_ACCESS_SECONDS", "900"))
AUTH_REFRESH_SECONDS = int(os.environ.get("AUTH_REFRESH_SECONDS", "1209600"))
ASSET_MAX_BYTES = int(os.environ.get("ASSET_MAX_BYTES", "2097152"))
INSPECT_BACKEND = os.environ.get("INSPECT_BACKEND", "builtin").strip().lower()
MAIL_PROVIDER = os.environ.get("MAIL_PROVIDER", "console").strip().lower()
DJANGO_ADMIN_PATH = os.environ.get("DJANGO_ADMIN_PATH", "staff-console").strip().strip("/")
if DJANGO_ADMIN_PATH in {"", "admin"}:
    raise ImproperlyConfigured("DJANGO_ADMIN_PATH must not be admin")
ADMIN_ALLOWED_IPS = _csv("ADMIN_ALLOWED_IPS")
_SAFE_KEY_ALPHABET = set("23456789abcdefghjkmnpqrstuvwxyz")
REDIRECT_KEY_ALPHABET = os.environ.get("REDIRECT_KEY_ALPHABET", "23456789abcdefghjkmnpqrstuvwxyz")
if len(set(REDIRECT_KEY_ALPHABET)) < 16 or any(
    char not in _SAFE_KEY_ALPHABET for char in REDIRECT_KEY_ALPHABET
):
    raise ImproperlyConfigured("REDIRECT_KEY_ALPHABET is outside the redirect contract")
REDIRECT_KEY_LENGTH = int(os.environ.get("REDIRECT_KEY_LENGTH", "8"))
if not 8 <= REDIRECT_KEY_LENGTH <= 32:
    raise ImproperlyConfigured("REDIRECT_KEY_LENGTH must stay between 8 and 32")
REDIRECT_STATUS = int(os.environ.get("REDIRECT_STATUS", "302"))
if REDIRECT_STATUS not in {302, 307}:
    raise ImproperlyConfigured("REDIRECT_STATUS must be 302 or 307")
REDIRECT_SCHEME = os.environ.get("REDIRECT_SCHEME", "https").strip().lower() or "https"
if REDIRECT_SCHEME not in {"https", "http"}:
    raise ImproperlyConfigured("REDIRECT_SCHEME must be https or http")
REDIRECT_CACHE_SECONDS = int(os.environ.get("REDIRECT_CACHE_SECONDS", "5"))
GEO_SOURCE = os.environ.get("GEO_SOURCE", "none").strip().lower() or "none"
if GEO_SOURCE not in {"none", "header", "local"}:
    raise ImproperlyConfigured("GEO_SOURCE must be none, header, or local")
GEOIP_PATH = os.environ.get("GEOIP_PATH", "").strip()
ANALYTICS_COLLECTION = _flag("ANALYTICS_COLLECTION", "false")
REVIEWS_PUBLISHED = _flag("REVIEWS_PUBLISHED", "false")
LEADS_ENABLED = _flag("LEADS_ENABLED", "false")
PAYMENTS_ENABLED = _flag("PAYMENTS_ENABLED", "false")
SITE_COUNTERS = _flag("SITE_COUNTERS", "false")
PUBLIC_INDEX = _flag("PUBLIC_INDEX", "false")
SUPPORT_INTAKE = _flag("SUPPORT_INTAKE", "false")
DATA_REGION = os.environ.get("DATA_REGION", "").strip()
PAYMENT_RECIPIENT = os.environ.get("PAYMENT_RECIPIENT", "").strip()
PAYMENT_INN = os.environ.get("PAYMENT_INN", "").strip()
SUBJECT_RESPONSE_DAYS = int(os.environ.get("SUBJECT_RESPONSE_DAYS", "10"))
if SUBJECT_RESPONSE_DAYS < 1:
    raise ImproperlyConfigured("SUBJECT_RESPONSE_DAYS must be at least 1")
META_PIXEL_ID = os.environ.get("META_PIXEL_ID", "").strip()
GOOGLE_ADS_ID = os.environ.get("GOOGLE_ADS_ID", "").strip()
WALLET_APPLE_CERT = os.environ.get("WALLET_APPLE_CERT", "")
WALLET_GOOGLE_ISSUER = os.environ.get("WALLET_GOOGLE_ISSUER", "")
SHOWCASE_COUNTER = _flag("SHOWCASE_COUNTER", "false")
SCAN_IP_MODE = os.environ.get("SCAN_IP_MODE", "none").strip().lower() or "none"
if SCAN_IP_MODE not in {"none", "truncated", "hash", "full"}:
    raise ImproperlyConfigured("SCAN_IP_MODE must be none, truncated, hash, or full")
SCAN_RETENTION_DAYS = int(os.environ.get("SCAN_RETENTION_DAYS", "0"))
AGGREGATE_RETENTION_DAYS = int(os.environ.get("AGGREGATE_RETENTION_DAYS", "0"))
SCAN_DEDUPE_SECONDS = int(os.environ.get("SCAN_DEDUPE_SECONDS", "60"))
SCAN_VISITOR_SALT = os.environ.get("SCAN_VISITOR_SALT", "provisional")
GA_MEASUREMENT_ID = os.environ.get("GA_MEASUREMENT_ID", "").strip()
METRIKA_COUNTER_ID = os.environ.get("METRIKA_COUNTER_ID", "").strip()
ORG_ROLES = os.environ.get("ORG_ROLES", "owner,admin,member,observer").strip()
WHITE_LABEL_PLANS = os.environ.get("WHITE_LABEL_PLANS", "").strip()
TOTP_KEY = os.environ.get("TOTP_KEY", "").strip()
API_RATE_LIMIT = int(os.environ.get("API_RATE_LIMIT", "0"))
API_RATE_WINDOW = int(os.environ.get("API_RATE_WINDOW", "60"))
if API_RATE_LIMIT < 0 or API_RATE_WINDOW < 1:
    raise ImproperlyConfigured("API_RATE_LIMIT and API_RATE_WINDOW are invalid")
BULK_ROW_LIMIT = int(os.environ.get("BULK_ROW_LIMIT", "0"))
if BULK_ROW_LIMIT < 0:
    raise ImproperlyConfigured("BULK_ROW_LIMIT must be zero or positive")
WEBHOOK_TRANSPORT = os.environ.get("WEBHOOK_TRANSPORT", "memory").strip().lower() or "memory"
if WEBHOOK_TRANSPORT not in {"memory", "http"}:
    raise ImproperlyConfigured("WEBHOOK_TRANSPORT must be memory or http")
WEBHOOK_MAX_ATTEMPTS = int(os.environ.get("WEBHOOK_MAX_ATTEMPTS", "3"))
if not 1 <= WEBHOOK_MAX_ATTEMPTS <= 8:
    raise ImproperlyConfigured("WEBHOOK_MAX_ATTEMPTS must stay between 1 and 8")
ACCOUNT_DELETE_DYNAMIC = os.environ.get("ACCOUNT_DELETE_DYNAMIC", "retire").strip().lower()
if ACCOUNT_DELETE_DYNAMIC not in {"retire", "hold"}:
    raise ImproperlyConfigured("ACCOUNT_DELETE_DYNAMIC must be retire or hold")
LANDING_BASE_HOST = os.environ.get("LANDING_BASE_HOST", "").strip().lower().rstrip(".")
STATUS_CHANNEL = os.environ.get("STATUS_CHANNEL", "")
SESSION_COOKIE_NAME = "qr_session"
CSRF_COOKIE_HTTPONLY = False

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": AUTH_MIN_PASSWORD_LENGTH},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
]

LANGUAGE_CODE = "ru"
LANGUAGES = [("ru", "Русский"), ("en", "English")]
TIME_ZONE = os.environ.get("TIME_ZONE", "UTC").strip() or "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
if DJANGO_ENV in {"local", "test"}:
    STATIC_ROOT.mkdir(parents=True, exist_ok=True)
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        if DJANGO_ENV in {"local", "test"}
        else "whitenoise.storage.CompressedManifestStaticFilesStorage"
    },
}
WHITENOISE_USE_FINDERS = DJANGO_ENV in {"local", "test"}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

TRUST_PROXY = _flag("TRUST_PROXY", "false")
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https") if TRUST_PROXY else None
SECURE_SSL_REDIRECT = False
SECURE_CONTENT_TYPE_NOSNIFF = True
REFERRER_POLICY = os.environ.get("REFERRER_POLICY", "strict-origin-when-cross-origin").strip()
SECURE_REFERRER_POLICY = REFERRER_POLICY
X_FRAME_OPTIONS = "DENY"
ENABLE_HSTS = _flag("ENABLE_HSTS", "false")
HSTS_SECONDS = int(os.environ.get("HSTS_SECONDS", "31536000"))
SESSION_COOKIE_SECURE = _flag("SESSION_COOKIE_SECURE", "false")
CSRF_COOKIE_SECURE = _flag("CSRF_COOKIE_SECURE", "false")
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_HTTPONLY = True
CSRF_TRUSTED_ORIGINS = _csv("CSRF_TRUSTED_ORIGINS")

CORS_ALLOWED_ORIGINS = _csv("CORS_ALLOWED_ORIGINS")
CORS_ALLOW_ALL_ORIGINS = False
CORS_ALLOW_CREDENTIALS = bool(CORS_ALLOWED_ORIGINS)

CONTENT_SECURITY_POLICY = os.environ.get(
    "CONTENT_SECURITY_POLICY",
    "default-src 'self'; base-uri 'self'; form-action 'self'; object-src 'none'; "
    "img-src 'self' data:; style-src 'self'; script-src 'self'; frame-ancestors 'none'",
).strip()
EMBED_FRAME_PATHS = tuple(_csv("EMBED_FRAME_PATHS"))
FRAME_ANCESTORS = os.environ.get("FRAME_ANCESTORS", "'none'").strip() or "'none'"

STORAGE_BACKEND = os.environ.get("STORAGE_BACKEND", "local").strip().lower()
STORAGE_LOCAL_ROOT = os.environ.get("STORAGE_LOCAL_ROOT", str(BASE_DIR / "var" / "storage"))
S3_ENDPOINT_URL = os.environ.get("S3_ENDPOINT_URL", "").strip()
S3_BUCKET = os.environ.get("S3_BUCKET", "").strip()
S3_ACCESS_KEY_ID = os.environ.get("S3_ACCESS_KEY_ID", "").strip()
S3_SECRET_ACCESS_KEY = os.environ.get("S3_SECRET_ACCESS_KEY", "").strip()
S3_REGION = os.environ.get("S3_REGION", "").strip()

QUEUE_BACKEND = os.environ.get("QUEUE_BACKEND", "inline").strip().lower()
CELERY_BROKER_URL = os.environ.get("CELERY_BROKER_URL", "").strip()
CELERY_RESULT_BACKEND = None
CELERY_TASK_IGNORE_RESULT = True
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_WORKER_HIJACK_ROOT_LOGGER = False

RATELIMIT_BACKEND = os.environ.get("RATELIMIT_BACKEND", "memory").strip().lower()
RATELIMIT_RULES = os.environ.get("RATELIMIT_RULES", "{}").strip() or "{}"
REDIS_URL = os.environ.get("REDIS_URL", "").strip()

if MAIL_PROVIDER == "console":
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
elif MAIL_PROVIDER == "locmem":
    EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
elif MAIL_PROVIDER == "smtp":
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = _required("EMAIL_HOST")
    EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
    EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "").strip()
    EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "").strip()
    EMAIL_USE_TLS = _flag("EMAIL_USE_TLS", "true")
else:
    raise ImproperlyConfigured("MAIL_PROVIDER must be console, locmem, or smtp")
DEFAULT_FROM_EMAIL = os.environ.get("MAIL_FROM", "").strip() or "noreply@localhost"

FRONTEND_DIST = Path(os.environ.get("FRONTEND_DIST", str(BASE_DIR.parent / "frontend" / "dist")))

LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").strip().upper()
LOG_DIR = os.environ.get("LOG_DIR", "").strip()
LOG_MAX_BYTES = int(os.environ.get("LOG_MAX_BYTES", str(10 * 1024 * 1024)))
LOG_BACKUP_COUNT = int(os.environ.get("LOG_BACKUP_COUNT", "5"))
LOGGING = build_logging_config(LOG_DIR, LOG_LEVEL, LOG_MAX_BYTES, LOG_BACKUP_COUNT)
