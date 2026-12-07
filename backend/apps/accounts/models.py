"""Accounts, one-time tokens, sessions, and the consent journal.

Public self-signup stays behind PUBLIC_SIGNUP. The consent rows are a schema
only: the switches that record them arrive with the policy phase.
"""

from __future__ import annotations

import uuid

from django.contrib.auth.models import AbstractUser
from django.contrib.auth.models import UserManager as DjangoUserManager
from django.db import models
from django.utils import timezone


class UserManager(DjangoUserManager):
    def _create(self, email: str, password: str | None, **extra):
        if not email:
            raise ValueError("email")
        email = self.normalize_email(email)
        extra.setdefault("username", uuid.uuid4().hex)
        user = self.model(email=email, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        extra.setdefault("status", "active")
        extra.setdefault("email_verified_at", timezone.now())
        if extra.get("is_staff") is not True or extra.get("is_superuser") is not True:
            raise ValueError("superuser")
        return self._create(email, password, **extra)


class User(AbstractUser):
    email = models.EmailField(unique=True)
    status = models.CharField(max_length=16, default="pending")
    email_verified_at = models.DateTimeField(null=True, blank=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    totp_secret = models.TextField(blank=True)
    totp_enabled = models.BooleanField(default=False)
    display_name = models.CharField(max_length=80, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    objects = UserManager()

    class Meta:
        indexes = [models.Index(fields=["status"])]


class OneTimeToken(models.Model):
    user = models.ForeignKey(User, null=True, blank=True, on_delete=models.CASCADE)
    email = models.EmailField(blank=True)
    purpose = models.CharField(max_length=16)
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["purpose", "email"])]


class SessionRecord(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    session_key = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True)


class RefreshToken(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class LoginAttempt(models.Model):
    email = models.EmailField(unique=True)
    failures = models.PositiveIntegerField(default=0)
    window_started = models.DateTimeField()


class RecoveryCode(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    code_hash = models.CharField(max_length=64)
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["user", "code_hash"])]


class Consent(models.Model):
    """One row per choice: registration, analytics, mailing, or the cookie banner."""

    user = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    kind = models.CharField(max_length=32)
    granted = models.BooleanField(default=False)
    source = models.CharField(max_length=64, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["user", "kind"])]


class SubjectRequest(models.Model):
    """A data-subject appeal. Email changes stay with a staff member."""

    user = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    kind = models.CharField(max_length=16)
    status = models.CharField(max_length=16, default="open")
    detail = models.CharField(max_length=400, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    due_at = models.DateTimeField()

    class Meta:
        indexes = [models.Index(fields=["status", "due_at"])]
