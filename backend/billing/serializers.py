
import uuid
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from repairs.models import RepairJob
from .models import Invoice, InvoiceItem, PaymentRecord


class InvoiceItemSerializer(serializers.ModelSerializer):
    line_total = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        read_only=True,
    )

    class Meta:
        model = InvoiceItem
        fields = [
            "id",
            "item_type",
            "description",
            "quantity",
            "unit_price",
            "line_total",
        ]
        read_only_fields = ["id", "line_total"]

    def validate_quantity(self, value):
        if value <= 0:
            raise serializers.ValidationError(
                "Quantity must be greater than zero."
            )
        return value

    def validate_unit_price(self, value):
        if value < 0:
            raise serializers.ValidationError(
                "Unit price cannot be negative."
            )
        return value


class InvoiceSerializer(serializers.ModelSerializer):
    items = InvoiceItemSerializer(many=True)

    repair_job_id = serializers.PrimaryKeyRelatedField(
        source="repair_job",
        queryset=RepairJob.objects.all(),
        write_only=True,
    )

    amount_paid = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        read_only=True,
    )

    balance_due = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        read_only=True,
    )

    customer_name = serializers.CharField(
        source="customer.user.get_full_name",
        read_only=True,
    )

    branch_name = serializers.CharField(
        source="branch.name",
        read_only=True,
    )

    class Meta:
        model = Invoice
        fields = [
            "id",
            "invoice_number",
            "repair_job_id",
            "customer",
            "customer_name",
            "branch",
            "branch_name",
            "issue_date",
            "due_date",
            "subtotal",
            "discount",
            "tax",
            "total_amount",
            "amount_paid",
            "balance_due",
            "status",
            "notes",
            "bill_image",
            "items",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "invoice_number",
            "customer",
            "branch",
            "subtotal",
            "total_amount",
            "amount_paid",
            "balance_due",
            "status",
            "bill_image",
            "created_at",
            "updated_at",
        ]

    def validate_discount(self, value):
        if value < 0:
            raise serializers.ValidationError(
                "Discount cannot be negative."
            )
        return value

    def validate_tax(self, value):
        if value < 0:
            raise serializers.ValidationError(
                "Tax cannot be negative."
            )
        return value

    def validate(self, attrs):
        items = attrs.get("items")

        if items is not None and not items:
            raise serializers.ValidationError({
                "items": "At least one invoice item is required."
            })

        repair_job = attrs.get("repair_job")

        if repair_job:
            if repair_job.status == RepairJob.Status.CANCELLED:
                raise serializers.ValidationError({
                    "repair_job_id": (
                        "Cannot create an invoice for a cancelled repair."
                    )
                })

        if items is not None:
            subtotal = sum(
                (
                    item["quantity"] * item["unit_price"]
                    for item in items
                ),
                Decimal("0.00"),
            )

            discount = attrs.get(
                "discount",
                Decimal("0.00"),
            )

            tax = attrs.get(
                "tax",
                Decimal("0.00"),
            )

            if discount > subtotal:
                raise serializers.ValidationError({
                    "discount": "Discount cannot exceed the subtotal."
                })

            if subtotal - discount + tax <= Decimal("0.00"):
                raise serializers.ValidationError({
                    "items": "Invoice total must be greater than zero."
                })

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        items_data = validated_data.pop("items")
        repair_job = validated_data.pop("repair_job")

        invoice_number = (
            f"INV-{timezone.localdate():%Y%m%d}-"
            f"{uuid.uuid4().hex[:10].upper()}"
        )

        invoice = Invoice.objects.create(
            repair_job=repair_job,
            customer=repair_job.customer,
            branch=repair_job.branch,
            invoice_number=invoice_number,
            **validated_data,
        )

        for item_data in items_data:
            InvoiceItem.objects.create(
                invoice=invoice,
                **item_data,
            )

        invoice.update_totals(save=False)
        invoice.status = Invoice.Status.UNPAID

        invoice.save(update_fields=[
            "subtotal",
            "total_amount",
            "status",
            "updated_at",
        ])

        return invoice


class PaymentRecordSerializer(serializers.ModelSerializer):
    recorded_by_name = serializers.CharField(
        source="recorded_by.get_full_name",
        read_only=True,
    )

    class Meta:
        model = PaymentRecord
        fields = [
            "id",
            "amount",
            "method",
            "status",
            "reference_number",
            "received_at",
            "recorded_by",
            "recorded_by_name",
            "notes",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "method",
            "status",
            "received_at",
            "recorded_by",
            "recorded_by_name",
            "created_at",
        ]

    def validate_amount(self, value):
        if value <= Decimal("0.00"):
            raise serializers.ValidationError(
                "Payment amount must be greater than zero."
            )
        return value
