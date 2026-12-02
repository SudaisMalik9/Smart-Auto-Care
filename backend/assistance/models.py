
from django.conf import settings
from django.db import models


class AssistanceCategory(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "Assistance categories"

    def __str__(self):
        return self.name


class AssistanceRequest(models.Model):

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        REQUESTED = "REQUESTED", "Mechanic Requested"
        ACCEPTED = "ACCEPTED", "Accepted"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        RESOLVED = "RESOLVED", "Resolved"
        CANCELLED = "CANCELLED", "Cancelled"

    customer = models.ForeignKey(
        "customers.CustomerProfile",
        on_delete=models.CASCADE,
        related_name="assistance_requests",
    )

    vehicle = models.ForeignKey(
        "customers.CustomerVehicle",
        on_delete=models.PROTECT,
        related_name="assistance_requests",
    )

    category = models.ForeignKey(
        AssistanceCategory,
        on_delete=models.PROTECT,
        related_name="assistance_requests",
    )

    description = models.TextField()

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )

    branch = models.ForeignKey(
        "workshops.WorkshopBranch",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="assistance_requests",
    )

    mechanic = models.ForeignKey(
        "staff.MechanicProfile",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assistance_requests",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["customer", "status"]),
            models.Index(fields=["branch", "status"]),
            models.Index(fields=["mechanic", "status"]),
        ]

    def __str__(self):
        return f"Help Request #{self.pk} - {self.status}"
