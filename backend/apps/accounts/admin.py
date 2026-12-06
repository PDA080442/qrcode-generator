from django.contrib import admin

from apps.accounts.models import Consent, User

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
