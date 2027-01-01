from datetime import timedelta
from decimal import Decimal

from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from appointments.models import Appointment
from assistance.models import AssistanceCategory, AssistanceRequest
from billing.models import Invoice, PaymentRecord
from customers.models import CustomerProfile, CustomerVehicle
from repairs.models import RepairJob
from workshops.models import (
    Workshop,
    WorkshopBranch,
    WorkshopReapprovalRequest,
    WorkshopService,
)


class BackendPerfAndSecurityTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="perf_admin",
            email="perf_admin@example.com",
            password="TestPass123!",
            role="ADMIN",
        )
        self.owner = User.objects.create_user(
            username="perf_owner",
            email="perf_owner@example.com",
            password="TestPass123!",
            role="WORKSHOP_OWNER",
        )
        self.customer = User.objects.create_user(
            username="perf_customer",
            email="perf_customer@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )
        self.profile = CustomerProfile.objects.create(user=self.customer)
        self.vehicle = CustomerVehicle.objects.create(
            customer=self.profile,
            make="Honda",
            model="Civic",
            year=2022,
            registration_number="PERF-1",
        )
        self.workshop = Workshop.objects.create(owner=self.owner, name="Perf Shop 1")
        self.branch = WorkshopBranch.objects.create(
            workshop=self.workshop,
            name="Branch 1",
            address="Addr 1",
            city="Islamabad",
            is_primary=True,
        )
        self.service = WorkshopService.objects.create(
            branch=self.branch,
            name="Oil Change",
            price="4000.00",
            estimated_duration_minutes=45,
        )

    @override_settings(DEBUG=True)
    def test_private_media_documents_are_blocked_even_in_debug_mode(self):
        res1 = self.client.get("/media/private/workshop_applications/secret.pdf")
        self.assertEqual(res1.status_code, status.HTTP_403_FORBIDDEN)

        res2 = self.client.get("/media/private/branch_applications/lease.pdf")
        self.assertEqual(res2.status_code, status.HTTP_403_FORBIDDEN)

    def test_invoice_amount_paid_uses_prefetched_payments_without_extra_queries(self):
        appt = Appointment.objects.create(
            customer=self.profile,
            vehicle=self.vehicle,
            branch=self.branch,
            service=self.service,
            preferred_datetime=timezone.now() + timedelta(days=1),
            status=Appointment.Status.COMPLETED,
        )
        job = RepairJob.objects.create(
            appointment=appt,
            branch=self.branch,
            vehicle=self.vehicle,
            customer=self.profile,
            status=RepairJob.Status.COMPLETED,
        )
        inv = Invoice.objects.create(
            repair_job=job,
            invoice_number="INV-PERF-01",
            customer=self.profile,
            branch=self.branch,
            subtotal=Decimal("5000.00"),
            total_amount=Decimal("5000.00"),
            status=Invoice.Status.PARTIALLY_PAID,
        )
        PaymentRecord.objects.create(
            invoice=inv,
            amount=Decimal("2000.00"),
            method=PaymentRecord.Method.CASH,
            status=PaymentRecord.Status.COMPLETED,
            recorded_by=self.owner,
        )

        prefetched_inv = Invoice.objects.prefetch_related("payments").get(pk=inv.pk)
        with self.assertNumQueries(0):
            self.assertEqual(prefetched_inv.amount_paid, Decimal("2000.00"))
            self.assertEqual(prefetched_inv.balance_due, Decimal("3000.00"))

    def test_assistance_and_moderation_lists_avoid_n_plus_one_queries(self):
        cat = AssistanceCategory.objects.create(name="Battery", is_active=True)
        for i in range(5):
            AssistanceRequest.objects.create(
                customer=self.profile,
                vehicle=self.vehicle,
                category=cat,
                description=f"SOS {i}",
                status=AssistanceRequest.Status.REQUESTED,
                branch=self.branch,
            )

        self.client.force_authenticate(user=self.owner)
        with self.assertNumQueries(1):
            res = self.client.get("/api/assistance/requests/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res.data), 5)

        for i in range(3):
            ws = Workshop.objects.create(owner=self.owner, name=f"Mod Shop {i}")
            WorkshopReapprovalRequest.objects.create(
                workshop=ws, requested_by=self.owner, message=f"Appeal {i}"
            )

        self.client.force_authenticate(user=self.admin)
        # Bounded queries regardless of workshop count (select_related + prefetch_related)
        with self.assertNumQueries(2):
            res_mod = self.client.get("/api/workshops/admin/moderation/workshops/")
        self.assertEqual(res_mod.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(res_mod.data), 4)
