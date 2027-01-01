
from django.db import transaction
from django.db.models import Prefetch
from django.http import FileResponse
from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import serializers

from accounts.models import User
from customers.models import CustomerProfile
from notifications.models import Notification
from notifications.services import create_notification
from repairs.models import RepairJob
from staff.models import BranchStaff
from workshops.access import (
    can_manage_branch as can_user_manage_branch,
    managed_branches_for_user,
)

from .models import Invoice, InvoiceItem, PaymentRecord
from .serializers import InvoiceSerializer, PaymentRecordSerializer


def is_admin(user):
    return user.is_authenticated and user.role == User.Role.ADMIN


def is_workshop_owner(user, branch):
    return (
        user.is_authenticated
        and user.role == User.Role.WORKSHOP_OWNER
        and branch.workshop.owner_id == user.id
        and branch.workshop.is_active
        and branch.is_active
    )


def active_branch_staff(user, branch):
    return BranchStaff.objects.filter(
        user=user,
        branch=branch,
        is_active=True,
    )


def can_manage_branch(user, branch):
    return can_user_manage_branch(user, branch)


def invoice_queryset():
    return Invoice.objects.select_related(
        "repair_job",
        "customer",
        "customer__user",
        "branch",
        "branch__workshop",
    ).prefetch_related(
        "items",
        "payments",
    )


def invoice_queryset_for_user(user):
    queryset = invoice_queryset()

    if is_admin(user):
        return queryset

    if user.role == User.Role.WORKSHOP_OWNER:
        return queryset.filter(
            branch__workshop__owner=user,
            branch__workshop__is_active=True,
            branch__is_active=True,
        )

    if user.role == User.Role.BRANCH_MANAGER:
        return queryset.filter(
            branch__in=managed_branches_for_user(user)
        ).distinct()

    customer_profile = CustomerProfile.objects.filter(
        user=user
    ).first()

    if customer_profile:
        return queryset.filter(customer=customer_profile)

    memberships = BranchStaff.objects.filter(
        user=user,
        is_active=True,
    ).exclude(
        position=BranchStaff.Position.MECHANIC
    )

    return queryset.filter(
        branch__staff_members__in=memberships
    ).distinct()


def notify_invoice_customer(invoice, title, message, notification_type):
    return create_notification(
        recipient=invoice.customer.user,
        notification_type=notification_type,
        title=title,
        message=message,
        related_url=f"/billing/invoices/{invoice.id}",
    )


def update_invoice_payment_status(invoice):
    amount_paid = invoice.amount_paid

    if amount_paid >= invoice.total_amount:
        invoice.status = Invoice.Status.PAID
    elif amount_paid > 0:
        invoice.status = Invoice.Status.PARTIALLY_PAID
    else:
        invoice.status = Invoice.Status.UNPAID

    invoice.save(update_fields=["status", "updated_at"])


class InvoiceListCreateView(APIView):

    def get(self, request):
        queryset = invoice_queryset_for_user(request.user)

        branch_id = request.query_params.get("branch")
        invoice_status = request.query_params.get("status")

        if branch_id:
            if not str(branch_id).isdigit():
                return Response(
                    {"branch": "Branch ID must be a valid integer."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(branch_id=int(branch_id))

        if invoice_status:
            valid_statuses = [
                choice[0] for choice in Invoice.Status.choices
            ]

            if invoice_status not in valid_statuses:
                return Response(
                    {"status": "Invalid invoice status."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            queryset = queryset.filter(status=invoice_status)

        serializer = InvoiceSerializer(
            queryset.distinct(),
            many=True,
            context={"request": request},
        )

        return Response(serializer.data)

    def post(self, request):
        repair_job_id = request.data.get("repair_job_id")

        if not repair_job_id:
            return Response(
                {"repair_job_id": "This field is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            repair_job = get_object_or_404(
                RepairJob.objects.select_for_update().select_related(
                    "branch",
                    "branch__workshop",
                    "customer",
                    "customer__user",
                ),
                pk=repair_job_id,
            )

            if not can_manage_branch(request.user, repair_job.branch):
                return Response(
                    {"detail": "You cannot create invoices for this branch."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            if Invoice.objects.filter(repair_job=repair_job).exists():
                return Response(
                    {"detail": "An invoice already exists for this repair."},
                    status=status.HTTP_409_CONFLICT,
                )

            serializer = InvoiceSerializer(
                data=request.data,
                context={"request": request},
            )
            serializer.is_valid(raise_exception=True)

            invoice = serializer.save()

            notify_invoice_customer(
                invoice,
                "New invoice issued",
                (
                    f"Invoice {invoice.invoice_number} has been issued "
                    f"for your repair. Total amount: "
                    f"{invoice.total_amount}."
                ),
                Notification.NotificationType.INVOICE,
            )

        invoice = invoice_queryset().get(pk=invoice.pk)

        return Response(
            InvoiceSerializer(
                invoice,
                context={"request": request},
            ).data,
            status=status.HTTP_201_CREATED,
        )


class InvoiceDetailView(APIView):

    def get(self, request, invoice_id):
        invoice = get_object_or_404(
            invoice_queryset_for_user(request.user),
            pk=invoice_id,
        )

        return Response(
            InvoiceSerializer(
                invoice,
                context={"request": request},
            ).data
        )


class InvoiceBillImageView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request, invoice_id):
        invoice = get_object_or_404(
            invoice_queryset_for_user(request.user),
            pk=invoice_id,
        )

        if not invoice.bill_image:
            return Response(
                {"detail": "No bill image was uploaded for this invoice."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            file_handle = invoice.bill_image.open("rb")
        except (FileNotFoundError, OSError):
            return Response(
                {"detail": "Bill image file could not be found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        return FileResponse(
            file_handle,
            filename=invoice.bill_image.name.split("/")[-1],
        )

    def patch(self, request, invoice_id):
        invoice = get_object_or_404(
            invoice_queryset(),
            pk=invoice_id,
        )

        if not can_manage_branch(request.user, invoice.branch):
            return Response(
                {"detail": "You cannot upload a bill image for this invoice."},
                status=status.HTTP_403_FORBIDDEN,
            )

        uploaded_file = request.FILES.get("bill_image")

        if not uploaded_file:
            return Response(
                {"bill_image": "This file is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        image_field = Invoice._meta.get_field("bill_image")

        try:
            image_field.clean(uploaded_file, None)
        except Exception as exc:
            if hasattr(exc, "messages"):
                return Response(
                    {"bill_image": exc.messages},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            raise

        invoice.bill_image = uploaded_file
        invoice.save(update_fields=["bill_image", "updated_at"])

        return Response({
            "detail": "Bill image uploaded successfully.",
            "bill_image": request.build_absolute_uri(
                invoice.bill_image.url
            ),
        })


class InvoicePaymentListCreateView(APIView):

    def get(self, request, invoice_id):
        invoice = get_object_or_404(
            invoice_queryset_for_user(request.user),
            pk=invoice_id,
        )

        payments = invoice.payments.select_related(
            "recorded_by"
        ).order_by("-created_at")

        serializer = PaymentRecordSerializer(
            payments,
            many=True,
        )

        return Response(serializer.data)

    def post(self, request, invoice_id):
        with transaction.atomic():
            invoice = get_object_or_404(
                Invoice.objects.select_for_update().select_related(
                    "customer",
                    "customer__user",
                    "branch",
                    "branch__workshop",
                ),
                pk=invoice_id,
            )

            if not can_manage_branch(request.user, invoice.branch):
                return Response(
                    {"detail": "You cannot record payments for this invoice."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            if invoice.status in (
                Invoice.Status.DRAFT,
                Invoice.Status.CANCELLED,
                Invoice.Status.REFUNDED,
            ):
                return Response(
                    {"detail": "Payments cannot be recorded for this invoice."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            serializer = PaymentRecordSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)

            amount = serializer.validated_data["amount"]

            if amount > invoice.balance_due:
                return Response(
                    {
                        "amount": (
                            f"Payment exceeds the outstanding balance "
                            f"of {invoice.balance_due}."
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            payment = PaymentRecord.objects.create(
                invoice=invoice,
                amount=amount,
                method=PaymentRecord.Method.CASH,
                status=PaymentRecord.Status.COMPLETED,
                reference_number=serializer.validated_data.get(
                    "reference_number",
                    "",
                ),
                notes=serializer.validated_data.get("notes", ""),
                recorded_by=request.user,
            )

            update_invoice_payment_status(invoice)

            notify_invoice_customer(
                invoice,
                "Payment recorded",
                (
                    f"A cash payment of {payment.amount} has been "
                    f"recorded for invoice {invoice.invoice_number}. "
                    f"Remaining balance: {invoice.balance_due}."
                ),
                Notification.NotificationType.PAYMENT,
            )

        return Response(
            PaymentRecordSerializer(payment).data,
            status=status.HTTP_201_CREATED,
        )
