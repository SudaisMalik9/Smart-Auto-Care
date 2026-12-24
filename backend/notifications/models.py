
from django.conf import settings
from django.db import models


class Notification(models.Model):
    class NotificationType(models.TextChoices):
        APPOINTMENT = "APPOINTMENT", "Appointment"
        MECHANIC_ASSIGNMENT = "MECHANIC_ASSIGNMENT", "Mechanic Assignment"
        REPAIR_UPDATE = "REPAIR_UPDATE", "Repair Update"
        CUSTOMER_APPROVAL = "CUSTOMER_APPROVAL", "Customer Approval"
        INVOICE = "INVOICE", "Invoice"
        PAYMENT = "PAYMENT", "Payment"
        WORKSHOP = "WORKSHOP", "Workshop"
        MAINTENANCE_REMINDER = "MAINTENANCE_REMINDER", "Maintenance Reminder"
        SYSTEM = "SYSTEM", "System"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    notification_type = models.CharField(
        max_length=30,
        choices=NotificationType.choices,
        default=NotificationType.SYSTEM,
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    related_url = models.CharField(max_length=500, blank=True)

    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["recipient", "is_read"],
                name="notif_recipient_read_idx",
            ),
            models.Index(
                fields=["recipient", "created_at"],
                name="notif_recipient_date_idx",
            ),
        ]

    def __str__(self):
        return f"{self.title} - {self.recipient}"


class DeviceToken(models.Model):
    class Platform(models.TextChoices):
        ANDROID = "ANDROID", "Android"
        IOS = "IOS", "iOS"
        WEB = "WEB", "Web"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="device_tokens",
    )
    token = models.TextField(unique=True)
    platform = models.CharField(
        max_length=10,
        choices=Platform.choices,
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user} - {self.platform}"


class PushDeliveryLog(models.Model):
    class Status(models.TextChoices):
        SENT = "SENT", "Sent"
        FAILED = "FAILED", "Failed"
        SKIPPED = "SKIPPED", "Skipped"

    notification = models.ForeignKey(
        Notification,
        on_delete=models.CASCADE,
        related_name="push_deliveries",
    )
    device_token = models.ForeignKey(
        DeviceToken,
        on_delete=models.CASCADE,
        related_name="push_deliveries",
    )
    provider = models.CharField(max_length=30)
    status = models.CharField(
        max_length=15,
        choices=Status.choices,
    )
    provider_message_id = models.CharField(max_length=255, blank=True)
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["notification", "status"],
                name="push_log_notif_status_idx",
            ),
            models.Index(
                fields=["device_token", "created_at"],
                name="push_log_device_date_idx",
            ),
        ]

    def __str__(self):
        return (
            f"Push #{self.pk} ({self.provider}:{self.status}) "
            f"for notification #{self.notification_id}"
        )
