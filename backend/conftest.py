import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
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

import pytest


@pytest.fixture(autouse=True)
def _reset_runtime():
    from infrastructure.metrics import reset_metrics
    from infrastructure.ratelimit import reset_counters

    reset_counters()
    reset_metrics()
    yield
    reset_counters()
    reset_metrics()
