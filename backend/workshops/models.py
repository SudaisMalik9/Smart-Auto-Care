
import uuid
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import (
    FileExtensionValidator,
    MaxValueValidator,
    MinValueValidator,
)
from django.db import models
from django.db.models import Q
from django.utils import timezone


def default_manager_invitation_expiry():
    return timezone.now() + timedelta(days=7)


def validate_business_document(file):
    if file.size > 5 * 1024 * 1024:
        raise ValidationError("Document must not exceed 5 MB.")

    extension = Path(file.name).suffix.lower()
    signatures = {
        ".pdf": b"%PDF-",
        ".jpg": b"\xff\xd8\xff",
        ".jpeg": b"\xff\xd8\xff",
        ".png": b"\x89PNG\r\n\x1a\n",
    }

    expected = signatures.get(extension)
    if expected is None:
        raise ValidationError("Upload a PDF, JPG, JPEG or PNG document.")

    file.seek(0)
    header = file.read(len(expected))
    file.seek(0)

    if not header.startswith(expected):
        raise ValidationError("The uploaded file is not a valid document.")


class Workshop(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="workshops",
        limit_choices_to={"role": "WORKSHOP_OWNER"},
    )
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    is_active = models.BooleanField(default=True)
    is_suspended = models.BooleanField(default=False)
    suspension_reason = models.TextField(blank=True)
    suspension_is_indefinite = models.BooleanField(default=False)
    suspension_until = models.DateTimeField(null=True, blank=True)
    suspended_at = models.DateTimeField(null=True, blank=True)
    suspended_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="suspended_workshops",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def refresh_suspension_status(self, save=True):
        """Auto-lift timed suspensions once suspension_until has passed."""
        if (
            self.is_suspended
            and not self.suspension_is_indefinite
            and self.suspension_until is not None
            and self.suspension_until <= timezone.now()
        ):
            self.is_suspended = False
            self.suspension_reason = ""
            self.suspension_is_indefinite = False
            self.suspension_until = None
            self.suspended_at = None
            self.suspended_by = None
            if save:
                self.save(
                    update_fields=[
                        "is_suspended",
                        "suspension_reason",
                        "suspension_is_indefinite",
                        "suspension_until",
                        "suspended_at",
                        "suspended_by",
                        "updated_at",
                    ]
                )
                WorkshopModerationLog.objects.create(
                    workshop=self,
                    action=WorkshopModerationLog.Action.AUTO_EXPIRED,
                    reason="Timed suspension expired automatically.",
                )
            return True
        return False


class WorkshopModerationLog(models.Model):
    class Action(models.TextChoices):
        SUSPEND = "SUSPEND", "Suspended"
        REACTIVATE = "REACTIVATE", "Reactivated"
        AUTO_EXPIRED = "AUTO_EXPIRED", "Auto-Expired"

    workshop = models.ForeignKey(
        Workshop,
        on_delete=models.CASCADE,
        related_name="moderation_logs",
    )
    action = models.CharField(
        max_length=20,
        choices=Action.choices,
    )
    reason = models.TextField(blank=True)
    indefinite = models.BooleanField(default=False)
    duration = models.PositiveIntegerField(null=True, blank=True)
    unit = models.CharField(max_length=15, blank=True)
    suspension_until = models.DateTimeField(null=True, blank=True)
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="workshop_moderation_actions",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["workshop", "created_at"],
                name="workshop_mod_log_idx",
            ),
        ]

    def __str__(self):
        return f"{self.workshop.name} - {self.action}"


class WorkshopReapprovalRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    workshop = models.ForeignKey(
        Workshop,
        on_delete=models.CASCADE,
        related_name="reapproval_requests",
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="workshop_reapproval_requests",
    )
    message = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    admin_note = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_reapproval_requests",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["workshop"],
                condition=Q(status="PENDING"),
                name="one_pending_reapproval_per_workshop",
            ),
        ]

    def __str__(self):
        return f"Re-approval #{self.pk} - {self.workshop.name} ({self.status})"


class WorkshopBranch(models.Model):
    workshop = models.ForeignKey(
        Workshop,
        on_delete=models.CASCADE,
        related_name="branches",
    )
    manager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_branches",
    )
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    address = models.TextField()
    city = models.CharField(max_length=100)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    is_primary = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["workshop__name", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["workshop", "name"],
                name="unique_branch_name_per_workshop",
            ),
            models.UniqueConstraint(
                fields=["workshop"],
                condition=Q(is_primary=True),
                name="one_primary_branch_per_workshop",
            ),
        ]

    def __str__(self):
        return f"{self.workshop.name} - {self.name}"


class BranchOperatingHours(models.Model):
    class Weekday(models.IntegerChoices):
        MONDAY = 0, "Monday"
        TUESDAY = 1, "Tuesday"
        WEDNESDAY = 2, "Wednesday"
        THURSDAY = 3, "Thursday"
        FRIDAY = 4, "Friday"
        SATURDAY = 5, "Saturday"
        SUNDAY = 6, "Sunday"

    branch = models.ForeignKey(
        WorkshopBranch,
        on_delete=models.CASCADE,
        related_name="operating_hours",
    )
    weekday = models.IntegerField(choices=Weekday.choices)
    is_closed = models.BooleanField(default=False)
    opening_time = models.TimeField(null=True, blank=True)
    closing_time = models.TimeField(null=True, blank=True)

    class Meta:
        ordering = ["weekday"]
        constraints = [
            models.UniqueConstraint(
                fields=["branch", "weekday"],
                name="unique_operating_hours_per_day",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        is_closed=True,
                        opening_time__isnull=True,
                        closing_time__isnull=True,
                    )
                    | Q(
                        is_closed=False,
                        opening_time__isnull=False,
                        closing_time__isnull=False,
                        closing_time__gt=models.F("opening_time"),
                    )
                ),
                name="valid_branch_operating_hours",
            ),
        ]

    def __str__(self):
        return f"{self.branch} - {self.get_weekday_display()}"

    def clean(self):
        super().clean()
        if self.is_closed:
            self.opening_time = None
            self.closing_time = None
        elif not self.opening_time or not self.closing_time:
            raise ValidationError(
                "Opening and closing times are required when the branch is open."
            )
        elif self.closing_time <= self.opening_time:
            raise ValidationError(
                "Closing time must be later than opening time."
            )


class WorkshopDepartment(models.Model):
    branch = models.ForeignKey(
        WorkshopBranch,
        on_delete=models.CASCADE,
        related_name="departments",
    )
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["branch", "name"],
                name="unique_department_per_branch",
            ),
        ]

    def __str__(self):
        return f"{self.branch.name} - {self.name}"


class WorkshopService(models.Model):
    branch = models.ForeignKey(
        WorkshopBranch,
        on_delete=models.CASCADE,
        related_name="services",
    )
    department = models.ForeignKey(
        WorkshopDepartment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="services",
    )
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    estimated_duration_minutes = models.PositiveIntegerField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["branch", "name"],
                name="unique_service_per_branch",
            ),
            models.CheckConstraint(
                condition=Q(price__gte=0),
                name="service_price_non_negative",
            ),
            models.CheckConstraint(
                condition=Q(estimated_duration_minutes__gt=0),
                name="service_duration_positive",
            ),
        ]

    def __str__(self):
        return f"{self.branch.name} - {self.name}"


class WorkshopOwnerApplication(models.Model):

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    applicant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="workshop_owner_applications",
        limit_choices_to={"role": "CUSTOMER"},
    )

    business_name = models.CharField(max_length=150)
    business_email = models.EmailField()
    business_phone = models.CharField(max_length=30)
    business_address = models.TextField()
    city = models.CharField(max_length=100)
    description = models.TextField(blank=True)

    business_document = models.FileField(
        upload_to="private/workshop_applications/",
        validators=[
            FileExtensionValidator(
                allowed_extensions=["pdf", "jpg", "jpeg", "png"]
            ),
            validate_business_document,
        ],
        blank=True,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )

    admin_note = models.TextField(blank=True)

    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_workshop_applications",
    )

    reviewed_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["applicant"],
                condition=Q(status="PENDING"),
                name="one_pending_workshop_application_per_user",
            ),
        ]

    def __str__(self):
        return f"{self.business_name} - {self.status}"


class BranchManagerInvitation(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PENDING_ADMIN_APPROVAL = "PENDING_ADMIN_APPROVAL", "Pending Admin Approval"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        EXPIRED = "EXPIRED", "Expired"
        REVOKED = "REVOKED", "Revoked"

    branch = models.ForeignKey(
        WorkshopBranch,
        on_delete=models.CASCADE,
        related_name="manager_invitations",
    )
    email = models.EmailField()
    phone = models.CharField(max_length=30, blank=True)
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="sent_branch_manager_invitations",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="branch_manager_invitations",
    )
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.PENDING,
    )
    expires_at = models.DateTimeField(default=default_manager_invitation_expiry)
    accepted_at = models.DateTimeField(null=True, blank=True)
    admin_note = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_branch_manager_invitations",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["email", "status"], name="bm_inv_email_status_idx"),
            models.Index(fields=["token", "status"], name="bm_inv_token_status_idx"),
        ]

    def __str__(self):
        return f"Manager Invite: {self.email} -> {self.branch.name} ({self.status})"

    def refresh_expiry(self, save=True):
        if (
            self.status == self.Status.PENDING
            and self.expires_at is not None
            and self.expires_at <= timezone.now()
        ):
            self.status = self.Status.EXPIRED
            if save:
                self.save(update_fields=["status", "updated_at"])
            return True
        return False


class BranchRegistrationApplication(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    class ManagerMode(models.TextChoices):
        NEW = "new", "Create New Manager"
        EXISTING = "existing", "Assign Existing User"
        NONE = "none", "No Manager Assigned"

    workshop = models.ForeignKey(
        Workshop,
        on_delete=models.CASCADE,
        related_name="branch_applications",
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="branch_registration_applications",
    )
    name = models.CharField(max_length=150)
    email = models.EmailField()
    phone = models.CharField(max_length=30)
    address = models.TextField()
    city = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    is_primary = models.BooleanField(default=False)

    branch_document = models.FileField(
        upload_to="private/branch_applications/",
        validators=[
            FileExtensionValidator(
                allowed_extensions=["pdf", "jpg", "jpeg", "png"]
            ),
            validate_business_document,
        ],
        blank=True,
    )

    manager_mode = models.CharField(
        max_length=20,
        choices=ManagerMode.choices,
        default=ManagerMode.NONE,
    )
    existing_manager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pending_branch_registrations",
    )
    manager_first_name = models.CharField(max_length=150, blank=True)
    manager_last_name = models.CharField(max_length=150, blank=True)
    manager_username = models.CharField(max_length=150, blank=True)
    manager_email = models.EmailField(blank=True)
    manager_phone = models.CharField(max_length=30, blank=True)
    manager_password_hash = models.CharField(max_length=255, blank=True)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    admin_note = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_branch_applications",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_branch = models.ForeignKey(
        WorkshopBranch,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="registration_applications",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["workshop", "name"],
                condition=Q(status="PENDING"),
                name="one_pending_branch_app_per_workshop_name",
            ),
        ]

    def __str__(self):
        return f"Branch Application: {self.workshop.name} - {self.name} ({self.status})"


class WorkshopReview(models.Model):
    """
    Verified customer review and 1-5 star rating for a workshop (and optional branch),
    tied to a completed Appointment or RepairJob to guarantee genuine service eligibility
    and prevent duplicate reviews for the same service experience.
    """

    workshop = models.ForeignKey(
        Workshop,
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    branch = models.ForeignKey(
        WorkshopBranch,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviews",
    )
    customer = models.ForeignKey(
        "customers.CustomerProfile",
        on_delete=models.CASCADE,
        related_name="workshop_reviews",
    )
    appointment = models.OneToOneField(
        "appointments.Appointment",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="review",
    )
    repair_job = models.OneToOneField(
        "repairs.RepairJob",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="review",
    )
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["workshop", "-created_at"],
                name="ws_review_ws_created_idx",
            ),
            models.Index(
                fields=["branch", "-created_at"],
                name="ws_review_br_created_idx",
            ),
        ]

    def clean(self):
        super().clean()
        errors = {}
        linked_appointment_id = self.appointment_id
        linked_repair_job_id = self.repair_job_id

        if self.appointment_id and self.repair_job_id:
            if self.repair_job.appointment_id != self.appointment_id:
                errors["repair_job"] = (
                    "The selected repair job does not belong to the selected "
                    "appointment."
                )

        service_branch_id = None
        service_workshop_id = None
        if self.repair_job_id:
            service_branch_id = self.repair_job.branch_id
            service_workshop_id = self.repair_job.branch.workshop_id
            if not linked_appointment_id and self.repair_job.appointment_id:
                linked_appointment_id = self.repair_job.appointment_id
        if self.appointment_id and service_branch_id is None:
            service_branch_id = self.appointment.branch_id
            service_workshop_id = self.appointment.branch.workshop_id

        if (
            service_workshop_id
            and self.workshop_id
            and self.workshop_id != service_workshop_id
        ):
            errors["workshop"] = "Review workshop must match the service workshop."

        if self.branch_id and self.workshop_id and self.branch.workshop_id != self.workshop_id:
            errors["branch"] = "Selected branch does not belong to this workshop."
        elif (
            service_branch_id
            and self.branch_id
            and self.branch_id != service_branch_id
        ):
            errors["branch"] = (
                "Selected branch must match the branch where the service was "
                "completed."
            )

        dup_q = Q()
        if linked_appointment_id:
            dup_q |= Q(appointment_id=linked_appointment_id) | Q(
                repair_job__appointment_id=linked_appointment_id
            )
        if linked_repair_job_id:
            dup_q |= Q(repair_job_id=linked_repair_job_id)

        if dup_q:
            qs = WorkshopReview.objects.filter(dup_q)
            if self.pk:
                qs = qs.exclude(pk=self.pk)
            if qs.exists():
                errors["__all__"] = (
                    "A review has already been submitted for this service."
                )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.workshop.name} - {self.rating}/5 by {self.customer.user.username}"
