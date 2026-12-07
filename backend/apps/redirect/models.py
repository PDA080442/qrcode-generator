"""Dynamic destinations, short links, landings, and custom domains.

A key or slug row is never deleted. Retiring it keeps the public identifier taken.
"""

from __future__ import annotations

from django.conf import settings
from django.db import models


class QrDestination(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    code = models.OneToOneField(
        "codes.QrCode",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="destination",
    )
    key = models.CharField(max_length=32, unique=True)
    status = models.CharField(max_length=16, default="active")
    default_url = models.CharField(max_length=2000, blank=True)
    password_hash = models.CharField(max_length=200, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    rules = models.JSONField(default=list)
    scan_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "qr_destinations"
        indexes = [models.Index(fields=["owner", "status"])]


class DestinationRevision(models.Model):
    destination = models.ForeignKey(
        QrDestination, on_delete=models.CASCADE, related_name="revisions"
    )
    url = models.CharField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["destination", "-created_at"])]


class ShortLink(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    slug = models.CharField(max_length=32, unique=True)
    status = models.CharField(max_length=16, default="active")
    destination = models.CharField(max_length=2000, blank=True)
    utm = models.JSONField(default=dict)
    password_hash = models.CharField(max_length=200, blank=True)
    rules = models.JSONField(default=list)
    click_count = models.PositiveIntegerField(default=0)
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "short_links"
        indexes = [models.Index(fields=["owner", "status"])]


class LandingPage(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    slug = models.CharField(max_length=32, unique=True)
    title = models.CharField(max_length=120)
    kind = models.CharField(max_length=32)
    blocks = models.JSONField(default=list)
    status = models.CharField(max_length=16, default="draft")
    publish = models.CharField(max_length=16, default="path")
    noindex = models.BooleanField(default=True)
    domain = models.ForeignKey("CustomDomain", null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "landing_pages"
        indexes = [models.Index(fields=["owner", "status"])]


class LandingForm(models.Model):
    """Schema only. Submissions stay off until the policy phase."""

    landing = models.OneToOneField(LandingPage, on_delete=models.CASCADE)
    title = models.CharField(max_length=120, blank=True)
    enabled = models.BooleanField(default=False)

    class Meta:
        db_table = "landing_forms"

    def save(self, *args, **kwargs):
        self.enabled = False
        super().save(*args, **kwargs)


class CustomDomain(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    organization = models.ForeignKey(
        "orgs.Organization", null=True, blank=True, on_delete=models.CASCADE
    )
    hostname = models.CharField(max_length=253, unique=True)
    status = models.CharField(max_length=16, default="pending")
    token = models.CharField(max_length=64)
    white_label = models.BooleanField(default=False)
    tls_mode = models.CharField(max_length=16, default="edge")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "custom_domains"
        indexes = [models.Index(fields=["owner", "status"])]


class HostBlock(models.Model):
    host = models.CharField(max_length=253, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "host_blocks"


class AbuseReport(models.Model):
    host = models.CharField(max_length=253)
    note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "abuse_reports"
