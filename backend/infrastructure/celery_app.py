"""Optional Celery application (OD-08). Imported only when a worker or the celery adapter runs."""

from __future__ import annotations

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("qr")
app.config_from_object("django.conf:settings", namespace="CELERY")


@app.task(name="render_pdf_eps")
def render_pdf_eps(payload: dict) -> None:
    from infrastructure.tasks import run_stub

    run_stub("render_pdf_eps", payload)


@app.task(name="send_email")
def send_email(payload: dict) -> None:
    from infrastructure.tasks import run_stub

    run_stub("send_email", payload)


@app.task(name="aggregate_analytics")
def aggregate_analytics(payload: dict) -> str:
    from infrastructure.tasks import aggregate_analytics as run_aggregate

    return run_aggregate(payload)


@app.task(name="render_static")
def render_static(payload: dict) -> str:
    from infrastructure.tasks import render_static as run_render

    return run_render(payload)


@app.task(name="record_redirect")
def record_redirect(payload: dict) -> str:
    from infrastructure.tasks import record_redirect as run_record

    return run_record(payload)
