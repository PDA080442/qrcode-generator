"""Object storage adapters (OD-07).

File bytes go to the filesystem or to S3-compatible storage, never to a BYTEA column.
The backend is chosen with STORAGE_BACKEND. Neither option is a locked product decision.
"""

from __future__ import annotations

from pathlib import Path

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


def safe_key(key: str) -> str:
    if not isinstance(key, str) or not key or key.startswith(("/", "\\")):
        raise ValueError("invalid storage key")
    if "\\" in key or "\x00" in key:
        raise ValueError("invalid storage key")
    parts = key.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise ValueError("invalid storage key")
    return key


class LocalFilesystemStorage:
    """Directory outside the web root. Default for local and self-host."""

    backend_name = "local"

    def __init__(self, root: str) -> None:
        self.root = Path(root).resolve()
        self.data_root = self.root / "data"
        self.meta_root = self.root / "meta"
        self.data_root.mkdir(parents=True, exist_ok=True)
        self.meta_root.mkdir(parents=True, exist_ok=True)

    def _data_path(self, key: str) -> Path:
        safe_key(key)
        path = (self.data_root / key).resolve()
        if self.data_root != path and self.data_root not in path.parents:
            raise ValueError("invalid storage key")
        return path

    def _meta_path(self, key: str) -> Path:
        path = (self.meta_root / f"{key}.content-type").resolve()
        if self.meta_root != path and self.meta_root not in path.parents:
            raise ValueError("invalid storage key")
        return path

    def put(self, key: str, data: bytes, content_type: str) -> str:
        if not isinstance(data, bytes):
            raise TypeError("storage data must be bytes")
        path = self._data_path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        meta = self._meta_path(key)
        meta.parent.mkdir(parents=True, exist_ok=True)
        meta.write_text(content_type, encoding="utf-8")
        return key

    def get(self, key: str) -> bytes:
        path = self._data_path(key)
        if not path.is_file():
            raise FileNotFoundError(key)
        return path.read_bytes()

    def delete(self, key: str) -> None:
        path = self._data_path(key)
        meta = self._meta_path(key)
        if path.is_file():
            path.unlink()
        if meta.is_file():
            meta.unlink()

    def exists(self, key: str) -> bool:
        return self._data_path(key).is_file()


class S3CompatibleStorage:
    """S3-compatible adapter. Endpoint, bucket, and region come from the environment."""

    backend_name = "s3"

    def __init__(
        self, endpoint_url: str, bucket: str, access_key: str, secret_key: str, region: str
    ):
        if not all([endpoint_url, bucket, access_key, secret_key, region]):
            raise ImproperlyConfigured(
                "S3_ENDPOINT_URL, S3_BUCKET, S3_ACCESS_KEY_ID, S3_SECRET_ACCESS_KEY, "
                "and S3_REGION are required when STORAGE_BACKEND=s3"
            )
        import boto3

        self._bucket = bucket
        self._client = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region,
        )

    def put(self, key: str, data: bytes, content_type: str) -> str:
        safe_key(key)
        self._client.put_object(Bucket=self._bucket, Key=key, Body=data, ContentType=content_type)
        return key

    def get(self, key: str) -> bytes:
        safe_key(key)
        response = self._client.get_object(Bucket=self._bucket, Key=key)
        return response["Body"].read()

    def delete(self, key: str) -> None:
        safe_key(key)
        self._client.delete_object(Bucket=self._bucket, Key=key)

    def exists(self, key: str) -> bool:
        from botocore.exceptions import ClientError

        safe_key(key)
        try:
            self._client.head_object(Bucket=self._bucket, Key=key)
        except ClientError as exc:
            status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
            code = exc.response.get("Error", {}).get("Code")
            if status == 404 or code in {"404", "NoSuchKey", "NotFound"}:
                return False
            raise
        return True


def storage_from_settings():
    backend = settings.STORAGE_BACKEND
    if backend == "local":
        return LocalFilesystemStorage(settings.STORAGE_LOCAL_ROOT)
    if backend == "s3":
        return S3CompatibleStorage(
            endpoint_url=settings.S3_ENDPOINT_URL,
            bucket=settings.S3_BUCKET,
            access_key=settings.S3_ACCESS_KEY_ID,
            secret_key=settings.S3_SECRET_ACCESS_KEY,
            region=settings.S3_REGION,
        )
    raise ImproperlyConfigured("STORAGE_BACKEND must be local or s3")
