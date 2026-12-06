"""Queue stubs. They record that work was requested and do not log the payload."""

from __future__ import annotations

import logging

logger = logging.getLogger("qr.tasks")

STUB_TASK_NAMES = ("render_pdf_eps", "send_email", "aggregate_analytics")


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
