from datetime import time, timedelta

from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from appointments.models import Appointment
from assistance.models import AssistanceCategory, AssistanceRequest
from customers.models import CustomerProfile, CustomerVehicle
from notifications.models import DeviceToken
from repairs.models import RepairJob
from staff.models import BranchStaff, MechanicProfile
from workshops.models import (
    BranchOperatingHours,
    Workshop,
    WorkshopBranch,
    WorkshopService,
)


class Commit1QAFixRegressionTests(APITestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            username="qa_customer",
            email="qa_customer@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )
        self.customer2 = User.objects.create_user(
            username="qa_customer2",
            email="qa_customer2@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )
        self.owner = User.objects.create_user(
            username="qa_owner",
            email="qa_owner@example.com",
            password="TestPass123!",
            role="WORKSHOP_OWNER",
        )
        self.mechanic = User.objects.create_user(
            username="qa_mechanic",
            email="qa_mechanic@example.com",
            password="TestPass123!",
            role="MECHANIC",
        )
        self.other_mechanic = User.objects.create_user(
            username="qa_other_mechanic",
            email="qa_other_mechanic@example.com",
            password="TestPass123!",
            role="MECHANIC",
        )

        self.customer_profile = CustomerProfile.objects.create(user=self.customer)
        self.vehicle = CustomerVehicle.objects.create(
            customer=self.customer_profile,
            make="Honda",
            model="Civic",
            year=2022,
            registration_number="QA-101",
        )
        self.workshop = Workshop.objects.create(
            owner=self.owner,
            name="QA Workshop",
        )
        self.branch = WorkshopBranch.objects.create(
            workshop=self.workshop,
            name="Main Branch",
            address="Main St",
            city="Islamabad",
            is_primary=True,
        )
        self.service = WorkshopService.objects.create(
            branch=self.branch,
            name="Oil Change",
            price="3500.00",
            estimated_duration_minutes=45,
        )
        MechanicProfile.objects.create(user=self.mechanic, is_available=True)
        MechanicProfile.objects.create(user=self.other_mechanic, is_available=True)
        self.staff_mech = BranchStaff.objects.create(
            branch=self.branch,
            user=self.mechanic,
            position=BranchStaff.Position.MECHANIC,
            is_active=True,
        )

    def test_booking_rejects_past_datetime(self):
        self.client.force_authenticate(user=self.customer)
        res = self.client.post(
            "/api/appointments/",
            {
                "branch": self.branch.id,
                "vehicle": self.vehicle.id,
                "service": self.service.id,
                "preferred_datetime": (timezone.now() - timedelta(hours=2)).isoformat(),
            },
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("preferred_datetime", res.data)

    def test_booking_validates_branch_operating_hours(self):
        future_day = timezone.localtime(timezone.now() + timedelta(days=2))
        BranchOperatingHours.objects.create(
            branch=self.branch,
            weekday=future_day.weekday(),
            is_closed=False,
            opening_time=time(9, 0),
            closing_time=time(17, 0),
        )
        self.client.force_authenticate(user=self.customer)

        # Outside operating hours (21:00) -> rejected
        late_dt = future_day.replace(hour=21, minute=0, second=0, microsecond=0)
        res_late = self.client.post(
            "/api/appointments/",
            {
                "branch": self.branch.id,
                "vehicle": self.vehicle.id,
                "service": self.service.id,
                "preferred_datetime": late_dt.isoformat(),
            },
            format="json",
        )
        self.assertEqual(res_late.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("preferred_datetime", res_late.data)

        # Inside operating hours (11:00) -> accepted
        valid_dt = future_day.replace(hour=11, minute=0, second=0, microsecond=0)
        res_ok = self.client.post(
            "/api/appointments/",
            {
                "branch": self.branch.id,
                "vehicle": self.vehicle.id,
                "service": self.service.id,
                "preferred_datetime": valid_dt.isoformat(),
            },
            format="json",
        )
        self.assertEqual(res_ok.status_code, status.HTTP_201_CREATED)

    def test_non_integer_branch_query_param_returns_400_not_500(self):
        self.client.force_authenticate(user=self.owner)
        endpoints = [
            "/api/appointments/?branch=abc",
            "/api/repairs/?branch=abc",
            "/api/billing/invoices/?branch=abc",
            "/api/chat/conversations/?branch=abc",
            "/api/assistance/requests/?branch=abc",
            "/api/staff/?branch=abc",
            "/api/staff/invitations/?branch=abc",
        ]
        for url in endpoints:
            res = self.client.get(url)
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST, msg=url)

    def test_logout_deactivates_device_token_and_allows_account_switch(self):
        self.client.force_authenticate(user=self.customer)
        reg = self.client.post(
            "/api/notifications/devices/",
            {"token": "shared-phone-fcm-token-1234567890", "platform": "ANDROID"},
            format="json",
        )
        self.assertEqual(reg.status_code, status.HTTP_201_CREATED)

        logout = self.client.post("/api/auth/logout/")
        self.assertEqual(logout.status_code, status.HTTP_200_OK)
        self.assertFalse(
            DeviceToken.objects.get(token="shared-phone-fcm-token-1234567890").is_active
        )

        # Second user signing in on same phone succeeds cleanly
        self.client.force_authenticate(user=self.customer2)
        reg2 = self.client.post(
            "/api/notifications/devices/",
            {"token": "shared-phone-fcm-token-1234567890", "platform": "ANDROID"},
            format="json",
        )
        self.assertEqual(reg2.status_code, status.HTTP_200_OK)
        dt = DeviceToken.objects.get(token="shared-phone-fcm-token-1234567890")
        self.assertEqual(dt.user_id, self.customer2.id)
        self.assertTrue(dt.is_active)

    def test_mechanic_sees_unassigned_requested_assistance_for_own_branch_only(self):
        cat = AssistanceCategory.objects.create(name="Flat Tire", is_active=True)
        req = AssistanceRequest.objects.create(
            customer=self.customer_profile,
            vehicle=self.vehicle,
            category=cat,
            description="Flat tire near highway",
            status=AssistanceRequest.Status.REQUESTED,
            branch=self.branch,
        )
        self.client.force_authenticate(user=self.mechanic)
        res_own = self.client.get("/api/assistance/requests/")
        self.assertEqual(res_own.status_code, status.HTTP_200_OK)
        self.assertEqual([item["id"] for item in res_own.data], [req.id])

        self.client.force_authenticate(user=self.other_mechanic)
        res_other = self.client.get("/api/assistance/requests/")
        self.assertEqual(res_other.status_code, status.HTTP_200_OK)
        self.assertEqual(res_other.data, [])

    def test_repair_completion_synchronizes_appointment_to_completed(self):
        appt = Appointment.objects.create(
            customer=self.customer_profile,
            vehicle=self.vehicle,
            branch=self.branch,
            service=self.service,
            assigned_mechanic=self.staff_mech,
            preferred_datetime=timezone.now() + timedelta(days=1),
            scheduled_datetime=timezone.now() + timedelta(days=1),
            status=Appointment.Status.IN_PROGRESS,
        )
        job = RepairJob.objects.create(
            appointment=appt,
            branch=self.branch,
            vehicle=self.vehicle,
            customer=self.customer_profile,
            assigned_mechanic=self.staff_mech,
            status=RepairJob.Status.QUALITY_CHECK,
        )
        self.client.force_authenticate(user=self.owner)
        res = self.client.post(
            f"/api/repairs/{job.id}/status/",
            {"status": RepairJob.Status.COMPLETED, "note": "All done"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        appt.refresh_from_db()
        self.assertEqual(appt.status, Appointment.Status.COMPLETED)

    def test_suspended_workshop_blocked_from_creating_branch_or_new_workshop(self):
        self.workshop.is_suspended = True
        self.workshop.suspension_is_indefinite = True
        self.workshop.save(update_fields=["is_suspended", "suspension_is_indefinite"])

        self.client.force_authenticate(user=self.owner)
        res_branch = self.client.post(
            f"/api/workshops/{self.workshop.id}/branches/",
            {"name": "Sneaky Branch", "address": "Road", "city": "Lahore"},
            format="json",
        )
        self.assertEqual(res_branch.status_code, status.HTTP_403_FORBIDDEN)

        res_ws = self.client.post(
            "/api/workshops/",
            {"name": "Bypass Workshop"},
            format="json",
        )
        self.assertEqual(res_ws.status_code, status.HTTP_403_FORBIDDEN)
