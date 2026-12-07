import pytest
from django.core.exceptions import ImproperlyConfigured
from django.test import override_settings

from infrastructure.queue import queue_from_settings
from infrastructure.storage import safe_key, storage_from_settings
from infrastructure.tasks import STUB_TASK_NAMES


def test_local_storage_roundtrip_and_rejects_traversal(tmp_path):
    with override_settings(STORAGE_BACKEND="local", STORAGE_LOCAL_ROOT=str(tmp_path)):
        store = storage_from_settings()
        store.put("logos/a.txt", b"abc", "text/plain")
        assert store.get("logos/a.txt") == b"abc"
        assert store.exists("logos/a.txt") is True
        store.delete("logos/a.txt")
        assert store.exists("logos/a.txt") is False
        with pytest.raises(ValueError):
            store.put("../secrets", b"no", "text/plain")
        with pytest.raises(ValueError):
            safe_key("/abs")


def test_unknown_storage_backend_is_rejected():
    with override_settings(STORAGE_BACKEND="bytea"), pytest.raises(ImproperlyConfigured):
        storage_from_settings()


def test_s3_adapter_uses_configured_endpoint(monkeypatch):
    created = {}

    class FakeBody:
        def read(self):
            return b"xyz"

    class FakeClient:
        def put_object(self, **kwargs):
            created["put"] = kwargs

        def get_object(self, **kwargs):
            return {"Body": FakeBody()}

        def delete_object(self, **kwargs):
            created["deleted"] = kwargs["Key"]

        def head_object(self, **kwargs):
            created["head"] = kwargs["Key"]

    def fake_client(*args, **kwargs):
        created["client"] = kwargs
        return FakeClient()

    monkeypatch.setattr("boto3.client", fake_client)
    with override_settings(
        STORAGE_BACKEND="s3",
        S3_ENDPOINT_URL="https://s3.example.invalid",
        S3_BUCKET="files",
        S3_ACCESS_KEY_ID="key",
        S3_SECRET_ACCESS_KEY="secret",
        S3_REGION="region-1",
    ):
        store = storage_from_settings()
        assert store.put("folder/file.bin", b"xyz", "application/octet-stream") == "folder/file.bin"
        assert store.get("folder/file.bin") == b"xyz"
        assert store.exists("folder/file.bin") is True
        store.delete("folder/file.bin")
    assert created["client"]["endpoint_url"] == "https://s3.example.invalid"
    assert created["put"]["Bucket"] == "files"
    assert created["put"]["Key"] == "folder/file.bin"
    assert created["deleted"] == "folder/file.bin"


def test_inline_stubs_do_not_log_the_payload():
    from infrastructure.logging import JsonFormatter

    secret = "BEGIN:VCARD\nFN:Hidden Person\nEND:VCARD"
    records = []

    class Capture:
        def handle(self, record):
            records.append(record)

    handler = logging_handler(records)
    logger = __import__("logging").getLogger("qr.tasks")
    logger.addHandler(handler)
    logger.setLevel("INFO")
    try:
        queue = queue_from_settings()
        assert queue.backend_name == "inline"
        for name in STUB_TASK_NAMES:
            queue.enqueue(name, {"payload": secret, "password": "hunter2"})
    finally:
        logger.removeHandler(handler)
    formatted = "\n".join(JsonFormatter().format(record) for record in records)
    assert "Hidden Person" not in formatted
    assert "hunter2" not in formatted
    assert "stub_task" in formatted


def test_celery_enqueue_redacts_the_logged_representation(monkeypatch):
    sent = {}

    class Result:
        id = "task-1"

    def fake_send_task(name, args=None, argsrepr=None, kwargsrepr=None):
        sent["name"] = name
        sent["argsrepr"] = argsrepr
        sent["kwargsrepr"] = kwargsrepr
        return Result()

    monkeypatch.setattr("infrastructure.celery_app.app.send_task", fake_send_task)
    with override_settings(QUEUE_BACKEND="celery", CELERY_BROKER_URL="redis://127.0.0.1:6399/0"):
        task_id = queue_from_settings().enqueue(
            "send_email",
            {"payload": "BEGIN:VCARD\nFN:Hidden\nEND:VCARD"},
        )
    assert task_id == "task-1"
    assert sent["name"] == "send_email"
    assert sent["argsrepr"] == "[redacted]"
    assert "Hidden" not in sent["argsrepr"]


def test_unknown_task_and_queue_backend():
    with pytest.raises(ValueError):
        queue_from_settings().enqueue("not-a-task", {})
    with override_settings(QUEUE_BACKEND="rq"), pytest.raises(ImproperlyConfigured):
        queue_from_settings()


def logging_handler(records):
    import logging

    class Capture(logging.Handler):
        def emit(self, record):
            records.append(record)

    return Capture()
