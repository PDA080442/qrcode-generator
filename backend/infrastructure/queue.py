"""Queue port (OD-08).

inline runs stubs in-process and needs no broker.
celery hands the same task names to a worker when QUEUE_BACKEND=celery.
"""

from __future__ import annotations

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from infrastructure.tasks import REAL_TASKS, STUB_TASKS


class InlineQueue:
    backend_name = "inline"

    def enqueue(self, task_name: str, payload: dict) -> str:
        real = REAL_TASKS.get(task_name)
        if real is not None:
            return real(payload)
        task = STUB_TASKS.get(task_name)
        if task is None:
            raise ValueError("unknown task")
        task(payload)
        return "inline"


class CeleryQueue:
    backend_name = "celery"

    def __init__(self, broker_url: str) -> None:
        if not broker_url:
            raise ImproperlyConfigured("CELERY_BROKER_URL is required when QUEUE_BACKEND=celery")
        self._broker_url = broker_url

    def enqueue(self, task_name: str, payload: dict) -> str:
        if task_name not in STUB_TASKS and task_name not in REAL_TASKS:
            raise ValueError("unknown task")
        from infrastructure.celery_app import app

        result = app.send_task(
            task_name,
            args=[payload],
            argsrepr="[redacted]",
            kwargsrepr="{}",
        )
        return str(result.id)


def queue_from_settings():
    backend = settings.QUEUE_BACKEND
    if backend == "inline":
        return InlineQueue()
    if backend == "celery":
        return CeleryQueue(settings.CELERY_BROKER_URL)
    raise ImproperlyConfigured("QUEUE_BACKEND must be inline or celery")
