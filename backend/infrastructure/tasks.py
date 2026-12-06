"""Queue stubs and the static render task. Payloads are not written to the log."""

from __future__ import annotations

import logging
import uuid

logger = logging.getLogger("qr.tasks")

STUB_TASK_NAMES = ("render_pdf_eps", "send_email", "aggregate_analytics")
RENDER_TASK = "render_static"
_RESULTS: dict[str, tuple[bytes, str]] = {}


def run_stub(task_name: str, payload: dict) -> None:
    if task_name not in STUB_TASK_NAMES:
        raise ValueError("unknown task")
    if not isinstance(payload, dict):
        raise TypeError("payload must be a dict")
    logger.info(
        "stub_task",
        extra={
            "event": "stub_task",
            "task": task_name,
            "has_input": bool(payload),
        },
    )


def render_pdf_eps(payload: dict) -> None:
    run_stub("render_pdf_eps", payload)


def send_email(payload: dict) -> None:
    run_stub("send_email", payload)


def aggregate_analytics(payload: dict) -> None:
    run_stub("aggregate_analytics", payload)


STUB_TASKS = {
    "render_pdf_eps": render_pdf_eps,
    "send_email": send_email,
    "aggregate_analytics": aggregate_analytics,
}


def render_static(payload: dict) -> str:
    from apps.codes.render import render_request

    data, content_type = render_request(payload)
    job_id = uuid.uuid4().hex
    _RESULTS[job_id] = (data, content_type)
    logger.info(
        "render_task",
        extra={"event": "render_task", "task": RENDER_TASK, "has_input": bool(payload)},
    )
    return job_id


def pop_render(job_id: str) -> tuple[bytes, str] | None:
    return _RESULTS.pop(job_id, None)


def record_redirect(payload: dict) -> str:
    from apps.redirect.service import record_redirect as run_record

    return run_record(payload)


REAL_TASKS = {RENDER_TASK: render_static, "record_redirect": record_redirect}
