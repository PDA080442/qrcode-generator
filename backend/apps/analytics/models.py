"""Scan and click events. Collection stays off until ANALYTICS_COLLECTION is on."""

from __future__ import annotations

from django.conf import settings
from django.db import models


class ScanEvent(models.Model):
    """Raw QR and landing events. Partitioned by bucket_month in PostgreSQL."""

    bucket_month = models.DateField()
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    code = models.ForeignKey("codes.QrCode", null=True, blank=True, on_delete=models.SET_NULL)
    ident = models.CharField(max_length=64)
    folder_id = models.PositiveIntegerField(null=True, blank=True)
    campaign = models.CharField(max_length=80, blank=True)
    occurred_at = models.DateTimeField()
    variant = models.CharField(max_length=16, blank=True)
    ip_token = models.CharField(max_length=64, blank=True)
    device = models.CharField(max_length=16, blank=True)
    os_name = models.CharField(max_length=16, blank=True)
    language = models.CharField(max_length=8, blank=True)
    country = models.CharField(max_length=2, blank=True)
    referer_host = models.CharField(max_length=253, blank=True)
    source = models.CharField(max_length=80, blank=True)
    consent = models.BooleanField(default=False)
    visitor_key = models.CharField(max_length=64)
    dedupe_key = models.CharField(max_length=64)
    subject = models.CharField(max_length=16, default="qr")

    class Meta:
        db_table = "scan_events"
        indexes = [
            models.Index(fields=["code", "occurred_at"]),
            models.Index(fields=["owner", "occurred_at"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["bucket_month", "dedupe_key"], name="scan_event_dedupe"
            ),
        ]


class ClickEvent(models.Model):
    """Short-link clicks. Separate from scan_events."""

    bucket_month = models.DateField()
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    ident = models.CharField(max_length=64)
    campaign = models.CharField(max_length=80, blank=True)
    occurred_at = models.DateTimeField()
    variant = models.CharField(max_length=16, blank=True)
    ip_token = models.CharField(max_length=64, blank=True)
    device = models.CharField(max_length=16, blank=True)
    os_name = models.CharField(max_length=16, blank=True)
    language = models.CharField(max_length=8, blank=True)
    country = models.CharField(max_length=2, blank=True)
    referer_host = models.CharField(max_length=253, blank=True)
    source = models.CharField(max_length=80, blank=True)
    consent = models.BooleanField(default=False)
    visitor_key = models.CharField(max_length=64)
    dedupe_key = models.CharField(max_length=64)

    class Meta:
        db_table = "click_events"
        indexes = [models.Index(fields=["owner", "occurred_at"])]
        constraints = [
            models.UniqueConstraint(
                fields=["bucket_month", "dedupe_key"], name="click_event_dedupe"
            ),
        ]


class ScanAggregate(models.Model):
    """Daily rollup. Kept after raw events are deleted."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    subject = models.CharField(max_length=16)
    ident = models.CharField(max_length=64)
    day = models.DateField()
    total = models.PositiveIntegerField(default=0)
    unique_count = models.PositiveIntegerField(default=0)
    hours = models.JSONField(default=list)
    devices = models.JSONField(default=dict)
    countries = models.JSONField(default=dict)
    sources = models.JSONField(default=dict)

    class Meta:
        db_table = "scan_aggregates"
        indexes = [models.Index(fields=["owner", "day"])]
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "subject", "ident", "day"], name="scan_aggregate_day"
            ),
        ]


class ShowcaseDay(models.Model):
    """Home-page hits. Not mixed into scan analytics."""

    day = models.DateField(unique=True)
    hits = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "showcase_days"


class GpsFix(models.Model):
    """Precise coordinates. A row exists only when the scanner opted in."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    ident = models.CharField(max_length=64)
    lat = models.DecimalField(max_digits=8, decimal_places=5)
    lng = models.DecimalField(max_digits=8, decimal_places=5)
    occurred_at = models.DateTimeField()
    consent = models.BooleanField(default=False)

    class Meta:
        db_table = "gps_fixes"
        constraints = [
            models.CheckConstraint(condition=models.Q(consent=True), name="gps_consent_required"),
        ]


class Geofence(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    ident = models.CharField(max_length=64)
    lat = models.DecimalField(max_digits=8, decimal_places=5)
    lng = models.DecimalField(max_digits=8, decimal_places=5)
    radius_m = models.PositiveIntegerField()
    url = models.CharField(max_length=500)

    class Meta:
        db_table = "geofences"
        indexes = [models.Index(fields=["ident"])]


class NotifyPref(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    digest = models.CharField(max_length=16, default="off")
    alert_min = models.PositiveIntegerField(default=0)
    unsubscribed_at = models.DateTimeField(null=True, blank=True)
    last_sent = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "notify_prefs"
