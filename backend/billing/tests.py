
import base64
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone

from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from appointments.models import Appointment
from billing.models import Invoice, PaymentRecord
from customers.models import CustomerProfile, CustomerVehicle
from notifications.models import Notification
from repairs.models import RepairJob
from staff.models import BranchStaff
from workshops.models import Workshop, WorkshopBranch, WorkshopService


class BillingAPITests(APITestCase):

    def setUp(self):
        self.customer_user = User.objects.create_user(
            username="billing_customer",
            email="billing_customer@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )

        self.other_customer_user = User.objects.create_user(
            username="billing_other_customer",
            email="billing_other_customer@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )

        self.owner = User.objects.create_user(
            username="billing_owner",
            email="billing_owner@example.com",
            password="TestPass123!",
            role="WORKSHOP_OWNER",
        )

        self.other_owner = User.objects.create_user(
            username="billing_other_owner",
            email="billing_other_owner@example.com",
            password="TestPass123!",
            role="WORKSHOP_OWNER",
        )

        self.admin = User.objects.create_user(
            username="billing_admin",
            email="billing_admin@example.com",
            password="TestPass123!",
            role="ADMIN",
        )

        self.mechanic_user = User.objects.create_user(
            username="billing_mechanic",
            email="billing_mechanic@example.com",
            password="TestPass123!",
            role="MECHANIC",
        )

        self.receptionist_user = User.objects.create_user(
            username="billing_receptionist",
            email="billing_receptionist@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )

        self.customer = CustomerProfile.objects.create(
            user=self.customer_user,
            phone="03001234567",
            city="Lahore",
        )

        self.other_customer = CustomerProfile.objects.create(
            user=self.other_customer_user,
        )

        self.vehicle = CustomerVehicle.objects.create(
            customer=self.customer,
            make="Toyota",
            model="Corolla",
            year=2022,
            registration_number="BILL-123",
        )

        self.other_vehicle = CustomerVehicle.objects.create(
            customer=self.other_customer,
            make="Honda",
            model="Civic",
            year=2023,
            registration_number="BILL-456",
        )

        self.workshop = Workshop.objects.create(
            owner=self.owner,
            name="Billing Test Workshop",
        )

        self.other_workshop = Workshop.objects.create(
            owner=self.other_owner,
            name="Other Billing Workshop",
        )

        self.branch = WorkshopBranch.objects.create(
            workshop=self.workshop,
            name="Main Branch",
            address="Main Road",
            city="Lahore",
            is_primary=True,
        )

        self.other_branch = WorkshopBranch.objects.create(
            workshop=self.other_workshop,
            name="Other Branch",
            address="Other Road",
            city="Karachi",
            is_primary=True,
        )

        self.service = WorkshopService.objects.create(
            branch=self.branch,
            name="General Service",
            description="General maintenance",
            price="2500.00",
            estimated_duration_minutes=60,
        )

        self.other_service = WorkshopService.objects.create(
            branch=self.other_branch,
            name="Other Service",
            description="Other workshop service",
            price="3000.00",
            estimated_duration_minutes=90,
        )

        self.mechanic_membership = BranchStaff.objects.create(
            branch=self.branch,
            user=self.mechanic_user,
            position=BranchStaff.Position.MECHANIC,
        )

        self.receptionist_membership = BranchStaff.objects.create(
            branch=self.branch,
            user=self.receptionist_user,
            position=BranchStaff.Position.RECEPTIONIST,
        )

    def create_repair_job(
        self,
        customer=None,
        vehicle=None,
        branch=None,
        service=None,
        repair_status=RepairJob.Status.IN_PROGRESS,
    ):
        customer = customer or self.customer
        vehicle = vehicle or self.vehicle
        branch = branch or self.branch
        service = service or self.service

        appointment = Appointment.objects.create(
            customer=customer,
            vehicle=vehicle,
            branch=branch,
            service=service,
            preferred_datetime=timezone.now(),
            status=Appointment.Status.COMPLETED,
        )

        return RepairJob.objects.create(
            appointment=appointment,
            branch=branch,
            vehicle=vehicle,
            customer=customer,
            status=repair_status,
        )

    def invoice_payload(self, repair_job, **overrides):
        payload = {
            "repair_job_id": repair_job.id,
            "discount": "10.00",
            "tax": "5.00",
            "notes": "Billing test invoice",
            "items": [
                {
                    "item_type": "LABOR",
                    "description": "Labor charges",
                    "quantity": 2,
                    "unit_price": "100.00",
                },
                {
                    "item_type": "PART",
                    "description": "Spare part",
                    "quantity": 1,
                    "unit_price": "50.00",
                },
            ],
        }

        payload.update(overrides)
        return payload

    def create_invoice(self, repair_job=None, actor=None):
        repair_job = repair_job or self.create_repair_job()

        self.client.force_authenticate(user=actor or self.owner)

        response = self.client.post(
            "/api/billing/invoices/",
            self.invoice_payload(repair_job),
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data,
        )

        return Invoice.objects.get(pk=response.data["id"])

    def test_owner_can_create_invoice_and_calculate_totals(self):
        repair_job = self.create_repair_job()
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            "/api/billing/invoices/",
            self.invoice_payload(repair_job),
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data,
        )

        invoice = Invoice.objects.get(repair_job=repair_job)

        self.assertTrue(invoice.invoice_number.startswith("INV-"))
        self.assertEqual(invoice.customer, self.customer)
        self.assertEqual(invoice.branch, self.branch)
        self.assertEqual(invoice.subtotal, 250)
        self.assertEqual(invoice.discount, 10)
        self.assertEqual(invoice.tax, 5)
        self.assertEqual(invoice.total_amount, 245)
        self.assertEqual(invoice.status, Invoice.Status.UNPAID)
        self.assertEqual(invoice.items.count(), 2)

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.customer_user,
                notification_type=Notification.NotificationType.INVOICE,
            ).exists()
        )

    def test_invoice_requires_at_least_one_item(self):
        repair_job = self.create_repair_job()
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            "/api/billing/invoices/",
            {
                "repair_job_id": repair_job.id,
                "items": [],
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_invoice_rejects_discount_greater_than_subtotal(self):
        repair_job = self.create_repair_job()
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            "/api/billing/invoices/",
            self.invoice_payload(
                repair_job,
                discount="300.00",
            ),
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_cancelled_repair_cannot_be_invoiced(self):
        repair_job = self.create_repair_job(
            repair_status=RepairJob.Status.CANCELLED,
        )

        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            "/api/billing/invoices/",
            self.invoice_payload(repair_job),
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_duplicate_invoice_for_repair_is_rejected(self):
        repair_job = self.create_repair_job()
        self.create_invoice(repair_job)

        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            "/api/billing/invoices/",
            self.invoice_payload(repair_job),
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_409_CONFLICT,
        )

    def test_other_workshop_owner_cannot_create_invoice(self):
        repair_job = self.create_repair_job()
        self.client.force_authenticate(user=self.other_owner)

        response = self.client.post(
            "/api/billing/invoices/",
            self.invoice_payload(repair_job),
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_admin_can_create_invoice(self):
        repair_job = self.create_repair_job()
        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            "/api/billing/invoices/",
            self.invoice_payload(repair_job),
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data,
        )

    def test_customer_can_only_list_own_invoices(self):
        own_repair = self.create_repair_job()

        other_repair = self.create_repair_job(
            customer=self.other_customer,
            vehicle=self.other_vehicle,
        )

        own_invoice = self.create_invoice(own_repair)
        self.create_invoice(other_repair)

        self.client.force_authenticate(user=self.customer_user)

        response = self.client.get("/api/billing/invoices/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id"], own_invoice.id)

    def test_customer_cannot_view_another_customers_invoice(self):
        other_repair = self.create_repair_job(
            customer=self.other_customer,
            vehicle=self.other_vehicle,
        )

        invoice = self.create_invoice(other_repair)

        self.client.force_authenticate(user=self.customer_user)

        response = self.client.get(
            f"/api/billing/invoices/{invoice.id}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_workshop_owner_can_list_own_invoices(self):
        own_invoice = self.create_invoice()

        other_repair = self.create_repair_job(
            customer=self.other_customer,
            vehicle=self.other_vehicle,
            branch=self.other_branch,
            service=self.other_service,
        )

        self.create_invoice(
            other_repair,
            actor=self.other_owner,
        )

        self.client.force_authenticate(user=self.owner)

        response = self.client.get("/api/billing/invoices/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id"], own_invoice.id)

    def test_mechanic_cannot_list_branch_invoices(self):
        self.create_invoice()
        self.client.force_authenticate(user=self.mechanic_user)

        response = self.client.get("/api/billing/invoices/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 0)

    def test_receptionist_can_list_branch_invoices(self):
        self.create_invoice()
        self.client.force_authenticate(user=self.receptionist_user)

        response = self.client.get("/api/billing/invoices/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_owner_can_record_partial_payment(self):
        invoice = self.create_invoice()
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            f"/api/billing/invoices/{invoice.id}/payments/",
            {
                "amount": "100.00",
                "reference_number": "CASH-001",
                "notes": "First payment",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data,
        )

        invoice.refresh_from_db()

        self.assertEqual(invoice.amount_paid, 100)
        self.assertEqual(invoice.balance_due, 145)
        self.assertEqual(
            invoice.status,
            Invoice.Status.PARTIALLY_PAID,
        )

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.customer_user,
                notification_type=Notification.NotificationType.PAYMENT,
            ).exists()
        )

    def test_full_payment_marks_invoice_as_paid(self):
        invoice = self.create_invoice()
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            f"/api/billing/invoices/{invoice.id}/payments/",
            {"amount": "245.00"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data,
        )

        invoice.refresh_from_db()

        self.assertEqual(invoice.amount_paid, 245)
        self.assertEqual(invoice.balance_due, 0)
        self.assertEqual(invoice.status, Invoice.Status.PAID)

    def test_overpayment_is_rejected(self):
        invoice = self.create_invoice()
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            f"/api/billing/invoices/{invoice.id}/payments/",
            {"amount": "300.00"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(invoice.payments.count(), 0)

    def test_zero_payment_is_rejected(self):
        invoice = self.create_invoice()
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            f"/api/billing/invoices/{invoice.id}/payments/",
            {"amount": "0.00"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_mechanic_cannot_record_payment(self):
        invoice = self.create_invoice()
        self.client.force_authenticate(user=self.mechanic_user)

        response = self.client.post(
            f"/api/billing/invoices/{invoice.id}/payments/",
            {"amount": "100.00"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_customer_can_view_own_payment_history(self):
        invoice = self.create_invoice()

        PaymentRecord.objects.create(
            invoice=invoice,
            amount="50.00",
            method=PaymentRecord.Method.CASH,
            status=PaymentRecord.Status.COMPLETED,
            recorded_by=self.owner,
        )

        self.client.force_authenticate(user=self.customer_user)

        response = self.client.get(
            f"/api/billing/invoices/{invoice.id}/payments/"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_bill_image_upload_accepts_valid_png(self):
        invoice = self.create_invoice()

        png_data = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/pZsAAAAASUVORK5CYII="
        )

        uploaded_file = SimpleUploadedFile(
            "bill.png",
            png_data,
            content_type="image/png",
        )

        with tempfile.TemporaryDirectory() as media_directory:
            with override_settings(MEDIA_ROOT=media_directory):
                self.client.force_authenticate(user=self.owner)

                response = self.client.patch(
                    f"/api/billing/invoices/{invoice.id}/bill-image/",
                    {"bill_image": uploaded_file},
                    format="multipart",
                )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data,
        )

        invoice.refresh_from_db()

        self.assertTrue(
            invoice.bill_image.name.startswith("billing/bills/")
        )

    def test_bill_image_upload_rejects_invalid_file(self):
        invoice = self.create_invoice()

        uploaded_file = SimpleUploadedFile(
            "bill.png",
            b"this is not a real image",
            content_type="image/png",
        )

        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            f"/api/billing/invoices/{invoice.id}/bill-image/",
            {"bill_image": uploaded_file},
            format="multipart",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_customer_cannot_upload_bill_image(self):
        invoice = self.create_invoice()

        uploaded_file = SimpleUploadedFile(
            "bill.png",
            b"invalid",
            content_type="image/png",
        )

        self.client.force_authenticate(user=self.customer_user)

        response = self.client.patch(
            f"/api/billing/invoices/{invoice.id}/bill-image/",
            {"bill_image": uploaded_file},
            format="multipart",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_authorized_users_can_download_bill_image_and_others_cannot(self):
        invoice = self.create_invoice()

        png_data = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/pZsAAAAASUVORK5CYII="
        )
        uploaded_file = SimpleUploadedFile(
            "receipt.png",
            png_data,
            content_type="image/png",
        )

        with tempfile.TemporaryDirectory() as media_directory:
            with override_settings(MEDIA_ROOT=media_directory):
                # No image yet -> 404.
                self.client.force_authenticate(user=self.customer_user)
                empty_res = self.client.get(
                    f"/api/billing/invoices/{invoice.id}/bill-image/"
                )
                self.assertEqual(empty_res.status_code, status.HTTP_404_NOT_FOUND)

                # Upload as owner.
                self.client.force_authenticate(user=self.owner)
                upload_res = self.client.patch(
                    f"/api/billing/invoices/{invoice.id}/bill-image/",
                    {"bill_image": uploaded_file},
                    format="multipart",
                )
                self.assertEqual(upload_res.status_code, status.HTTP_200_OK)

                # Customer can download own invoice bill image.
                self.client.force_authenticate(user=self.customer_user)
                customer_res = self.client.get(
                    f"/api/billing/invoices/{invoice.id}/bill-image/"
                )
                self.assertEqual(customer_res.status_code, status.HTTP_200_OK)
                content = b"".join(customer_res.streaming_content)
                if customer_res.file_to_stream is not None:
                    customer_res.file_to_stream.close()
                self.assertEqual(content, png_data)

                # Another customer cannot download it.
                self.client.force_authenticate(user=self.other_customer_user)
                other_res = self.client.get(
                    f"/api/billing/invoices/{invoice.id}/bill-image/"
                )
                self.assertEqual(other_res.status_code, status.HTTP_404_NOT_FOUND)
