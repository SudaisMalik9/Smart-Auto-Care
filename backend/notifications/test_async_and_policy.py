import threading
from datetime import timedelta
from unittest.mock import patch

from django.core import mail
from django.test import SimpleTestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from appointments.models import Appointment
from chat.models import Conversation
from customers.models import CustomerProfile, CustomerVehicle
from notifications.async_dispatcher import (
    run_with_retries,
    submit_background_task,
    wait_for_pending_tasks,
)
from notifications.models import Notification
from notifications.services import create_notification
from repairs.models import RepairJob
from workshops.models import Workshop, WorkshopBranch, WorkshopService


class AsyncDispatcherUnitTests(SimpleTestCase):
    @override_settings(
        NOTIFICATION_ASYNC_DELIVERY=True,
        NOTIFICATION_FORCE_ASYNC_IN_TESTS=True,
    )
    def test_submit_background_task_runs_off_request_thread(self):
        main_thread_id = threading.get_ident()
        observed = {}

        def _work():
            observed["worker_thread_id"] = threading.get_ident()
            observed["thread_name"] = threading.current_thread().name

        future = submit_background_task(_work, task_name="test_off_thread")
        self.assertIsNotNone(future)
        self.assertTrue(wait_for_pending_tasks(timeout=5.0))
        self.assertIn("worker_thread_id", observed)
        self.assertNotEqual(observed["worker_thread_id"], main_thread_id)
        self.assertTrue(observed["thread_name"].startswith("sac-notify"))

    @override_settings(
        NOTIFICATION_MAX_RETRIES=2,
        NOTIFICATION_RETRY_BACKOFF_SECONDS=0.0,
    )
    def test_run_with_retries_recovers_after_transient_failures(self):
        attempts = {"count": 0}

        def _flaky():
            attempts["count"] += 1
            if attempts["count"] < 3:
                raise ConnectionError("Temporary SMTP hiccup")
            return True

        result = run_with_retries(_flaky, task_name="flaky_test")
        self.assertTrue(result)
        self.assertEqual(attempts["count"], 3)


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    EMAIL_NOTIFICATIONS_ENABLED=True,
    PUSH_NOTIFICATION_BACKEND="console",
)
class NotificationEmailPolicyTests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="pol_owner",
            email="pol_owner@example.com",
            password="TestPass123!",
            role="WORKSHOP_OWNER",
        )
        self.manager = User.objects.create_user(
            username="pol_manager",
            email="pol_manager@example.com",
            password="TestPass123!",
            role="BRANCH_MANAGER",
        )
        self.customer = User.objects.create_user(
            username="pol_customer",
            email="pol_customer@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )
        self.customer_profile = CustomerProfile.objects.create(user=self.customer)
        self.vehicle = CustomerVehicle.objects.create(
            customer=self.customer_profile,
            make="Toyota",
            model="Corolla",
            year=2021,
            registration_number="POL-101",
        )
        self.workshop = Workshop.objects.create(owner=self.owner, name="Policy Workshop")
        self.branch = WorkshopBranch.objects.create(
            workshop=self.workshop,
            manager=self.manager,
            name="Policy Branch",
            address="Street 1",
            city="Islamabad",
            is_primary=True,
        )
        self.service = WorkshopService.objects.create(
            branch=self.branch,
            name="Brake Service",
            price="5000.00",
            estimated_duration_minutes=60,
        )
        mail.outbox.clear()

    def test_duplicate_notification_is_deduplicated_within_window(self):
        n1 = create_notification(
            recipient=self.customer,
            notification_type=Notification.NotificationType.SYSTEM,
            title="Same Alert",
            message="Duplicate test body",
            send_push=False,
            send_email=False,
        )
        n2 = create_notification(
            recipient=self.customer,
            notification_type=Notification.NotificationType.SYSTEM,
            title="Same Alert",
            message="Duplicate test body",
            send_push=False,
            send_email=False,
        )
        self.assertEqual(n1.id, n2.id)
        self.assertEqual(
            Notification.objects.filter(recipient=self.customer, title="Same Alert").count(),
            1,
        )

    def test_welcome_email_sent_on_registration(self):
        with self.captureOnCommitCallbacks(execute=True):
            res = self.client.post(
                "/api/auth/register/",
                {
                    "username": "new_welcome_user",
                    "email": "welcome_user@example.com",
                    "first_name": "Ali",
                    "last_name": "Raza",
                    "password": "StrongPassword123!",
                    "password_confirm": "StrongPassword123!",
                },
                format="json",
            )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["welcome_user@example.com"])
        self.assertIn("Welcome", mail.outbox[0].subject)

    def test_new_vehicle_registration_sends_email_and_notification(self):
        self.client.force_authenticate(user=self.customer)
        with self.captureOnCommitCallbacks(execute=True):
            res = self.client.post(
                "/api/customers/vehicles/",
                {
                    "make": "Honda",
                    "model": "City",
                    "year": 2023,
                    "registration_number": "ICT-999",
                },
                format="json",
            )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.customer.email])
        self.assertIn("New vehicle registered", mail.outbox[0].subject)

    def test_chat_messages_suppress_email_delivery(self):
        conv = Conversation.objects.create(
            customer=self.customer_profile,
            branch=self.branch,
            subject="Oil inquiry",
        )
        self.client.force_authenticate(user=self.customer)
        with self.captureOnCommitCallbacks(execute=True):
            res = self.client.post(
                f"/api/chat/conversations/{conv.id}/messages/",
                {"content": "Hello, is my car ready?"},
                format="json",
            )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(mail.outbox), 0)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.owner, title="New chat message"
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.manager, title="New chat message"
            ).exists()
        )

    def test_booking_cancel_notifies_customer_owner_and_branch_manager(self):
        appt = Appointment.objects.create(
            customer=self.customer_profile,
            vehicle=self.vehicle,
            branch=self.branch,
            service=self.service,
            preferred_datetime=timezone.now() + timedelta(days=2),
            status=Appointment.Status.PENDING,
        )
        self.client.force_authenticate(user=self.customer)
        with self.captureOnCommitCallbacks(execute=True):
            res = self.client.post(
                f"/api/appointments/{appt.id}/cancel/",
                {"reason": "Schedule changed"},
                format="json",
            )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        recipients = {msg.to[0] for msg in mail.outbox}
        self.assertEqual(
            recipients,
            {self.customer.email, self.owner.email, self.manager.email},
        )

    def test_branch_manager_invite_for_existing_user_sends_single_email(self):
        existing_candidate = User.objects.create_user(
            username="existing_bm_cand",
            email="existing_bm_cand@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )
        self.client.force_authenticate(user=self.owner)
        with self.captureOnCommitCallbacks(execute=True):
            res = self.client.post(
                f"/api/workshops/branches/{self.branch.id}/manager-invitations/",
                {"email": existing_candidate.email},
                format="json",
            )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [existing_candidate.email])

    def test_intermediate_repair_status_suppresses_email_but_completed_sends_email(self):
        appt = Appointment.objects.create(
            customer=self.customer_profile,
            vehicle=self.vehicle,
            branch=self.branch,
            service=self.service,
            preferred_datetime=timezone.now() + timedelta(days=1),
            status=Appointment.Status.IN_PROGRESS,
        )
        job = RepairJob.objects.create(
            appointment=appt,
            branch=self.branch,
            vehicle=self.vehicle,
            customer=self.customer_profile,
            status=RepairJob.Status.VEHICLE_RECEIVED,
        )
        self.client.force_authenticate(user=self.owner)

        with self.captureOnCommitCallbacks(execute=True):
            res1 = self.client.post(
                f"/api/repairs/{job.id}/status/",
                {"status": RepairJob.Status.INSPECTION},
                format="json",
            )
        self.assertEqual(res1.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 0)

        job.status = RepairJob.Status.QUALITY_CHECK
        job.save(update_fields=["status"])

        with self.captureOnCommitCallbacks(execute=True):
            res2 = self.client.post(
                f"/api/repairs/{job.id}/status/",
                {"status": RepairJob.Status.COMPLETED},
                format="json",
            )
        self.assertEqual(res2.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.customer.email])
