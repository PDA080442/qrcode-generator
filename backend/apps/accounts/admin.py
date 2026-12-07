from django.contrib import admin

from apps.accounts.models import Consent, SubjectRequest, User

admin.site.site_header = "QR"


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("email", "status", "is_staff", "is_active", "deleted_at")
    search_fields = ("email",)
    readonly_fields = ("password", "deleted_at", "email_verified_at", "totp_enabled")
    exclude = ("totp_secret",)
    ordering = ("email",)


@admin.register(Consent)
class ConsentAdmin(admin.ModelAdmin):
    list_display = ("kind", "granted", "source", "recorded_at")
    readonly_fields = ("user", "kind", "granted", "source", "recorded_at")


@admin.register(SubjectRequest)
class SubjectRequestAdmin(admin.ModelAdmin):
    list_display = ("kind", "status", "due_at", "created_at")
    readonly_fields = ("user", "kind", "status", "detail", "created_at", "due_at")
