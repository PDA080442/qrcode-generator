"""Static codes, folders, tags, design templates, and file metadata.

File bytes stay in object storage. PostgreSQL keeps the key and the check status.
"""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models


class Folder(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    organization = models.ForeignKey(
        "orgs.Organization", null=True, blank=True, on_delete=models.CASCADE
    )
    project = models.ForeignKey("orgs.Project", null=True, blank=True, on_delete=models.CASCADE)
    name = models.CharField(max_length=80)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["owner", "name"])]


class Tag(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    name = models.CharField(max_length=40)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["owner", "name"], name="tag_owner_name"),
        ]


class QrCode(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    organization = models.ForeignKey(
        "orgs.Organization", null=True, blank=True, on_delete=models.SET_NULL
    )
    folder = models.ForeignKey(Folder, null=True, blank=True, on_delete=models.SET_NULL)
    tags = models.ManyToManyField(Tag, blank=True)
    title = models.CharField(max_length=120)
    kind = models.CharField(max_length=32)
    mode = models.CharField(max_length=16, default="static")
    payload = models.TextField()
    ecc = models.CharField(max_length=1, default="M")
    version = models.PositiveSmallIntegerField(default=0)
    style = models.JSONField(default=dict)
    status = models.CharField(max_length=16, default="active")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["owner", "-created_at"]),
            models.Index(fields=["owner", "kind"]),
            models.Index(fields=["owner", "status"]),
            models.Index(fields=["organization", "-created_at"]),
        ]


class CodeGrant(models.Model):
    code = models.ForeignKey(QrCode, on_delete=models.CASCADE, related_name="grants")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    role = models.CharField(max_length=16)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["code", "user"], name="grant_code_user"),
        ]


class Lead(models.Model):
    """Visitor details from a digital card. Writes stay behind LEADS_ENABLED."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=160)
    contact = models.CharField(max_length=160)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class ReviewNote(models.Model):
    """Private review message. Writes stay behind REVIEWS_PUBLISHED."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    score = models.PositiveSmallIntegerField()
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class DesignTemplate(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    organization = models.ForeignKey(
        "orgs.Organization", null=True, blank=True, on_delete=models.CASCADE
    )
    name = models.CharField(max_length=80)
    style = models.JSONField(default=dict)
    locked = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)


class Asset(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    organization = models.ForeignKey(
        "orgs.Organization", null=True, blank=True, on_delete=models.CASCADE
    )
    kind = models.CharField(max_length=16)
    size = models.PositiveIntegerField()
    sha256 = models.CharField(max_length=64)
    storage_key = models.CharField(max_length=200, unique=True)
    content_type = models.CharField(max_length=80)
    status = models.CharField(max_length=16, default="pending")
    original_name = models.CharField(max_length=80, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["owner", "sha256"], name="asset_owner_hash"),
        ]
        indexes = [models.Index(fields=["owner", "status"])]
