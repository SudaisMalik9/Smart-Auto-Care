
from django.contrib import admin

from .models import Notification, DeviceToken, PushDeliveryLog


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "recipient",
        "notification_type",
        "is_read",
        "created_at",
    )
    list_filter = (
        "notification_type",
        "is_read",
        "created_at",
    )
    search_fields = (
        "title",
        "message",
        "recipient__username",
        "recipient__email",
    )
    readonly_fields = ("created_at", "read_at")


@admin.register(DeviceToken)
class DeviceTokenAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "platform",
        "is_active",
        "created_at",
        "updated_at",
    )
    list_filter = ("platform", "is_active")
    search_fields = ("user__username", "user__email")
    readonly_fields = ("created_at", "updated_at")


@admin.register(PushDeliveryLog)
class PushDeliveryLogAdmin(admin.ModelAdmin):
    list_display = (
        "notification",
        "device_token",
        "provider",
        "status",
        "created_at",
    )
    list_filter = ("provider", "status", "created_at")
    search_fields = (
        "notification__title",
        "device_token__user__username",
        "provider_message_id",
        "error_message",
    )
    readonly_fields = ("created_at",)
