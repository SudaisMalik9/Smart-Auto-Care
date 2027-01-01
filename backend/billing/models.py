
from decimal import Decimal
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


def validate_bill_image(file):
    if file.size > 5 * 1024 * 1024:
        raise ValidationError("Bill image must not exceed 5 MB.")

    extension = Path(file.name).suffix.lower()

    signatures = {
        ".jpg": b"\xff\xd8\xff",
        ".jpeg": b"\xff\xd8\xff",
        ".png": b"\x89PNG\r\n\x1a\n",
    }

    expected = signatures.get(extension)

    if expected is None:
        raise ValidationError("Upload a JPG, JPEG or PNG image.")

    file.seek(0)
    header = file.read(len(expected))
    file.seek(0)

    if not header.startswith(expected):
        raise ValidationError("The uploaded file is not a valid image.")


class Invoice(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        UNPAID = "UNPAID", "Unpaid"
        PARTIALLY_PAID = "PARTIALLY_PAID", "Partially Paid"
        PAID = "PAID", "Paid"
        OVERDUE = "OVERDUE", "Overdue"
        CANCELLED = "CANCELLED", "Cancelled"
        REFUNDED = "REFUNDED", "Refunded"

    repair_job = models.OneToOneField(
        "repairs.RepairJob",
        on_delete=models.PROTECT,
        related_name="invoice",
    )
    invoice_number = models.CharField(
        max_length=30,
        unique=True,
    )
    customer = models.ForeignKey(
        "customers.CustomerProfile",
        on_delete=models.PROTECT,
        related_name="invoices",
    )
    branch = models.ForeignKey(
        "workshops.WorkshopBranch",
        on_delete=models.PROTECT,
        related_name="invoices",
    )
    issue_date = models.DateField(default=timezone.localdate)
    due_date = models.DateField(null=True, blank=True)
    subtotal = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(0)],
    )
    discount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(0)],
    )
    tax = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(0)],
    )
    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(0)],
    )
    bill_image = models.ImageField(
        upload_to="billing/bills/%Y/%m/",
        blank=True,
        null=True,
        validators=[validate_bill_image],
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def calculate_total(self):
        return max(
            self.subtotal - self.discount + self.tax,
            Decimal("0.00"),
        )

    def update_totals(self, save=True):
        self.subtotal = sum(
            (item.line_total for item in self.items.all()),
            Decimal("0.00"),
        )
        self.total_amount = self.calculate_total()

        if save:
            self.save(update_fields=[
                "subtotal",
                "total_amount",
                "updated_at",
            ])

    @property
    def amount_paid(self):
        prefetched = getattr(self, "_prefetched_objects_cache", None)
        if prefetched and "payments" in prefetched:
            return sum(
                (
                    p.amount
                    for p in prefetched["payments"]
                    if p.status == PaymentRecord.Status.COMPLETED
                ),
                Decimal("0.00"),
            )
        return self.payments.filter(
            status=PaymentRecord.Status.COMPLETED
        ).aggregate(
            total=models.Sum("amount")
        )["total"] or Decimal("0.00")

    @property
    def balance_due(self):
        return max(
            self.total_amount - self.amount_paid,
            Decimal("0.00"),
        )

    def __str__(self):
        return self.invoice_number


class InvoiceItem(models.Model):
    class ItemType(models.TextChoices):
        LABOR = "LABOR", "Labor"
        PART = "PART", "Spare Part"
        OTHER = "OTHER", "Other"

    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.CASCADE,
        related_name="items",
    )
    item_type = models.CharField(
        max_length=10,
        choices=ItemType.choices,
    )
    description = models.CharField(max_length=255)
    quantity = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
    )
    unit_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0)],
    )
    line_total = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def calculate_line_total(self):
        return self.quantity * self.unit_price

    def save(self, *args, **kwargs):
        self.line_total = self.calculate_line_total()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.description


class PaymentRecord(models.Model):
    class Method(models.TextChoices):
        CASH = "CASH", "Cash"
        BANK_TRANSFER = "BANK_TRANSFER", "Bank Transfer"
        CARD = "CARD", "Card (Manually Recorded)"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"
        REFUNDED = "REFUNDED", "Refunded"

    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    method = models.CharField(
        max_length=20,
        choices=Method.choices,
    )
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.COMPLETED,
    )
    reference_number = models.CharField(
        max_length=100,
        blank=True,
    )
    received_at = models.DateTimeField(default=timezone.now)
    recorded_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        related_name="recorded_payments",
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.invoice.invoice_number} - {self.amount}"
