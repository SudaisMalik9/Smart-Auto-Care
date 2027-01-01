from datetime import date, timedelta

from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from appointments.models import Appointment
from customers.models import (
    CustomerProfile,
    CustomerVehicle,
    MaintenanceReminder,
    VehicleServiceRecord,
)
from repairs.models import RepairJob
from staff.models import BranchStaff
from workshops.models import Workshop, WorkshopBranch, WorkshopService


class VehicleServiceRecordAPITests(APITestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            username="svc_customer",
            email="svc_customer@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )
        self.other_customer = User.objects.create_user(
            username="svc_other_customer",
            email="svc_other_customer@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )
        self.owner = User.objects.create_user(
            username="svc_owner",
            email="svc_owner@example.com",
            password="TestPass123!",
            role="WORKSHOP_OWNER",
        )
        self.unrelated_owner = User.objects.create_user(
            username="svc_unrelated_owner",
            email="svc_unrelated_owner@example.com",
            password="TestPass123!",
            role="WORKSHOP_OWNER",
        )
        self.mechanic = User.objects.create_user(
            username="svc_mechanic",
            email="svc_mechanic@example.com",
            password="TestPass123!",
            role="MECHANIC",
        )
        self.unrelated_mechanic = User.objects.create_user(
            username="svc_unrelated_mech",
            email="svc_unrelated_mech@example.com",
            password="TestPass123!",
            role="MECHANIC",
        )

        self.customer_profile = CustomerProfile.objects.create(user=self.customer)
        self.other_profile = CustomerProfile.objects.create(user=self.other_customer)
        self.vehicle = CustomerVehicle.objects.create(
            customer=self.customer_profile,
            make="Honda",
            model="Civic",
            year=2022,
            registration_number="SVC-2022",
            current_mileage=40000,
        )

        self.workshop = Workshop.objects.create(owner=self.owner, name="Service Workshop")
        self.branch = WorkshopBranch.objects.create(
            workshop=self.workshop,
            name="Main Branch",
            address="Road 1",
            city="Islamabad",
            is_primary=True,
        )
        self.other_workshop = Workshop.objects.create(
            owner=self.unrelated_owner, name="Unrelated Workshop"
        )
        self.other_branch = WorkshopBranch.objects.create(
            workshop=self.other_workshop,
            name="Other Branch",
            address="Road 2",
            city="Lahore",
            is_primary=True,
        )
        self.service = WorkshopService.objects.create(
            branch=self.branch,
            name="Oil Change",
            price="4500.00",
            estimated_duration_minutes=45,
        )
        self.staff_mech = BranchStaff.objects.create(
            branch=self.branch,
            user=self.mechanic,
            position=BranchStaff.Position.MECHANIC,
            is_active=True,
        )
        BranchStaff.objects.create(
            branch=self.other_branch,
            user=self.unrelated_mechanic,
            position=BranchStaff.Position.MECHANIC,
            is_active=True,
        )
        self.appt = Appointment.objects.create(
            customer=self.customer_profile,
            vehicle=self.vehicle,
            branch=self.branch,
            service=self.service,
            assigned_mechanic=self.staff_mech,
            preferred_datetime=timezone.now() + timedelta(days=1),
            scheduled_datetime=timezone.now() + timedelta(days=1),
            status=Appointment.Status.IN_PROGRESS,
        )
        self.repair_job = RepairJob.objects.create(
            appointment=self.appt,
            branch=self.branch,
            vehicle=self.vehicle,
            customer=self.customer_profile,
            assigned_mechanic=self.staff_mech,
            status=RepairJob.Status.QUALITY_CHECK,
        )

    def test_customer_can_log_oil_change_and_auto_create_next_reminder(self):
        self.client.force_authenticate(user=self.customer)
        today = date.today()
        res = self.client.post(
            f"/api/customers/vehicles/{self.vehicle.id}/service-records/",
            {
                "service_type": "OIL_CHANGE",
                "service_date": today.isoformat(),
                "service_mileage_km": 45000,
                "next_service_mileage_km": 50000,
                "next_service_date": (today + timedelta(days=90)).isoformat(),
                "oil_type": "5W-30 Full Synthetic",
                "notes": "Changed oil and OEM filter",
            },
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.vehicle.refresh_from_db()
        self.assertEqual(self.vehicle.current_mileage, 45000)

        reminder = MaintenanceReminder.objects.filter(
            vehicle=self.vehicle, title="Next Oil Change"
        ).first()
        self.assertIsNotNone(reminder)
        self.assertEqual(reminder.due_mileage, 50000)
        self.assertEqual(reminder.interval_km, 5000)

        # Vehicle list exposes last_oil_change summary
        v_res = self.client.get("/api/customers/vehicles/")
        self.assertEqual(v_res.status_code, status.HTTP_200_OK)
        self.assertEqual(
            v_res.data[0]["last_oil_change"]["oil_change_mileage_km"], 45000
        )
        self.assertEqual(
            v_res.data[0]["last_oil_change"]["next_oil_change_mileage_km"], 50000
        )

    def test_authorized_mechanic_can_log_oil_change_but_unrelated_staff_forbidden(self):
        # Authorized mechanic who services the vehicle at self.branch -> allowed
        self.client.force_authenticate(user=self.mechanic)
        res_ok = self.client.post(
            f"/api/customers/vehicles/{self.vehicle.id}/service-records/",
            {
                "service_type": "OIL_CHANGE",
                "service_date": date.today().isoformat(),
                "service_mileage_km": 45500,
                "next_service_mileage_km": 50500,
                "oil_type": "0W-20 Synthetic",
            },
            format="json",
        )
        self.assertEqual(res_ok.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res_ok.data["recorded_by_role"], "MECHANIC")

        # Unrelated mechanic -> 403 Forbidden
        self.client.force_authenticate(user=self.unrelated_mechanic)
        res_unrel_mech = self.client.post(
            f"/api/customers/vehicles/{self.vehicle.id}/service-records/",
            {
                "service_type": "OIL_CHANGE",
                "service_mileage_km": 46000,
            },
            format="json",
        )
        self.assertEqual(res_unrel_mech.status_code, status.HTTP_403_FORBIDDEN)

        # Unrelated workshop owner -> 403 Forbidden
        self.client.force_authenticate(user=self.unrelated_owner)
        res_unrel_owner = self.client.get(
            f"/api/customers/vehicles/{self.vehicle.id}/service-records/"
        )
        self.assertEqual(res_unrel_owner.status_code, status.HTTP_403_FORBIDDEN)

        # Another customer -> 403 Forbidden
        self.client.force_authenticate(user=self.other_customer)
        res_other_cust = self.client.get(
            f"/api/customers/vehicles/{self.vehicle.id}/service-records/"
        )
        self.assertEqual(res_other_cust.status_code, status.HTTP_403_FORBIDDEN)

    def test_validation_rejects_invalid_next_mileage_or_date(self):
        self.client.force_authenticate(user=self.customer)
        today = date.today()
        res_bad_km = self.client.post(
            f"/api/customers/vehicles/{self.vehicle.id}/service-records/",
            {
                "service_type": "OIL_CHANGE",
                "service_date": today.isoformat(),
                "service_mileage_km": 50000,
                "next_service_mileage_km": 49000,
            },
            format="json",
        )
        self.assertEqual(res_bad_km.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("next_service_mileage_km", res_bad_km.data)

        res_bad_date = self.client.post(
            f"/api/customers/vehicles/{self.vehicle.id}/service-records/",
            {
                "service_type": "OIL_CHANGE",
                "service_date": today.isoformat(),
                "service_mileage_km": 50000,
                "next_service_date": (today - timedelta(days=1)).isoformat(),
            },
            format="json",
        )
        self.assertEqual(res_bad_date.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("next_service_date", res_bad_date.data)

    def test_repair_completion_with_oil_changed_creates_service_record(self):
        self.client.force_authenticate(user=self.mechanic)
        res = self.client.post(
            f"/api/repairs/{self.repair_job.id}/status/",
            {
                "status": RepairJob.Status.COMPLETED,
                "service_mileage_km": 47000,
                "oil_changed": True,
                "oil_type": "5W-30 Synthetic",
                "next_service_mileage_km": 52000,
                "next_service_date": (date.today() + timedelta(days=120)).isoformat(),
            },
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        record = VehicleServiceRecord.objects.filter(
            vehicle=self.vehicle, repair_job=self.repair_job
        ).first()
        self.assertIsNotNone(record)
        self.assertEqual(record.service_mileage_km, 47000)
        self.assertEqual(record.next_service_mileage_km, 52000)
