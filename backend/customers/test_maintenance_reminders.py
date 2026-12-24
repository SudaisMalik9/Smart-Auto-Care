from datetime import timedelta
from decimal import Decimal

from django.test import override_settings
from django.utils import timezone

from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from accounts.models import User
from appointments.models import Appointment
from customers.models import CustomerProfile, CustomerVehicle, MaintenanceReminder
from notifications.models import Notification
from repairs.models import RepairJob
from workshops.models import Workshop, WorkshopBranch, WorkshopService


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    EMAIL_NOTIFICATIONS_ENABLED=False,
    PUSH_NOTIFICATION_BACKEND="console",
)
class VehicleMileageAndMaintenanceReminderTests(APITestCase):
    def setUp(self):
        self.customer_user = User.objects.create_user(
            username="rem_customer",
            email="rem_customer@example.com",
            password="StrongPassword!123",
            role=User.Role.CUSTOMER,
        )
        self.customer_profile = CustomerProfile.objects.create(
            user=self.customer_user
        )
        self.other_customer_user = User.objects.create_user(
            username="rem_other_customer",
            email="rem_other@example.com",
            password="StrongPassword!123",
            role=User.Role.CUSTOMER,
        )
        self.other_profile = CustomerProfile.objects.create(
            user=self.other_customer_user
        )
        self.owner = User.objects.create_user(
            username="rem_owner",
            email="rem_owner@example.com",
            password="StrongPassword!123",
            role=User.Role.WORKSHOP_OWNER,
        )
        self.workshop = Workshop.objects.create(
            owner=self.owner,
            name="Precision Garage",
        )
        self.branch = WorkshopBranch.objects.create(
            workshop=self.workshop,
            name="Main Branch",
            address="Street 1",
            city="Islamabad",
            is_primary=True,
        )
        self.service = WorkshopService.objects.create(
            branch=self.branch,
            name="Full Service",
            price=Decimal("5000.00"),
            estimated_duration_minutes=60,
        )

    def _auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def test_vehicle_type_mileage_and_automatic_reminder_notifications(self):
        self._auth(self.customer_user)

        # Create vehicle with vehicle_type and current_mileage
        veh_resp = self.client.post(
            "/api/customers/vehicles/",
            {
                "make": "Honda",
                "model": "Civic",
                "year": 2021,
                "registration_number": "LEA-2021",
                "vehicle_type": "CAR",
                "current_mileage": 40000,
            },
            format="json",
        )
        self.assertEqual(veh_resp.status_code, status.HTTP_201_CREATED)
        vehicle_id = veh_resp.data["id"]
        self.assertEqual(veh_resp.data["vehicle_type"], "CAR")
        self.assertEqual(veh_resp.data["current_mileage"], 40000)

        # Create mileage-based reminder using interval_km (auto-computes due_mileage=45000)
        rem_resp = self.client.post(
            "/api/customers/reminders/",
            {
                "vehicle": vehicle_id,
                "title": "Engine Oil Change",
                "interval_km": 5000,
                "warning_threshold_km": 500,
            },
            format="json",
        )
        self.assertEqual(rem_resp.status_code, status.HTTP_201_CREATED)
        rem_id = rem_resp.data["id"]
        self.assertEqual(rem_resp.data["due_mileage"], 45000)
        self.assertEqual(rem_resp.data["remaining_km"], 5000)
        self.assertEqual(rem_resp.data["status"], "ACTIVE")

        # Update mileage into warning zone (44,600 km) -> DUE + 1 notification
        patch_due = self.client.patch(
            f"/api/customers/vehicles/{vehicle_id}/",
            {"current_mileage": 44600},
            format="json",
        )
        self.assertEqual(patch_due.status_code, status.HTTP_200_OK)

        rem = MaintenanceReminder.objects.get(pk=rem_id)
        self.assertEqual(rem.status, MaintenanceReminder.Status.DUE)
        notifs = Notification.objects.filter(
            recipient=self.customer_user,
            notification_type=Notification.NotificationType.MAINTENANCE_REMINDER,
        )
        self.assertEqual(notifs.count(), 1)
        self.assertIn("due soon", notifs.first().title.lower())

        # Second mileage update still inside DUE zone -> no duplicate notification!
        self.client.patch(
            f"/api/customers/vehicles/{vehicle_id}/",
            {"current_mileage": 44750},
            format="json",
        )
        self.assertEqual(notifs.count(), 1)

        # Update mileage past 45,000 km -> OVERDUE + 1 escalation notification (total 2)
        self.client.patch(
            f"/api/customers/vehicles/{vehicle_id}/",
            {"current_mileage": 45100},
            format="json",
        )
        rem.refresh_from_db()
        self.assertEqual(rem.status, MaintenanceReminder.Status.OVERDUE)
        self.assertEqual(notifs.count(), 2)

        # Complete reminder with auto_schedule_next=True -> creates next reminder due at 50,200 km
        comp_resp = self.client.post(
            f"/api/customers/reminders/{rem_id}/complete/",
            {"completed_mileage": 45200, "auto_schedule_next": True},
            format="json",
        )
        self.assertEqual(comp_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(comp_resp.data["reminder"]["status"], "COMPLETED")
        next_rem = comp_resp.data["next_reminder"]
        self.assertIsNotNone(next_rem)
        self.assertEqual(next_rem["due_mileage"], 50200)
        self.assertEqual(next_rem["status"], "ACTIVE")

        vehicle = CustomerVehicle.objects.get(pk=vehicle_id)
        self.assertEqual(vehicle.current_mileage, 45200)

        # Completing a RepairJob with mileage=50500 automatically triggers next reminder -> OVERDUE!
        appt = Appointment.objects.create(
            customer=self.customer_profile,
            vehicle=vehicle,
            branch=self.branch,
            service=self.service,
            preferred_datetime=timezone.now() + timedelta(days=1),
            status=Appointment.Status.IN_PROGRESS,
        )
        repair = RepairJob.objects.create(
            appointment=appt,
            branch=self.branch,
            customer=self.customer_profile,
            vehicle=vehicle,
            status=RepairJob.Status.QUALITY_CHECK,
        )

        self._auth(self.owner)
        complete_repair = self.client.post(
            f"/api/repairs/{repair.id}/status/",
            {"status": "COMPLETED", "note": "Done", "mileage": 50500},
            format="json",
        )
        self.assertEqual(complete_repair.status_code, status.HTTP_200_OK)

        vehicle.refresh_from_db()
        self.assertEqual(vehicle.current_mileage, 50500)
        next_rem_obj = MaintenanceReminder.objects.get(pk=next_rem["id"])
        self.assertEqual(next_rem_obj.status, MaintenanceReminder.Status.OVERDUE)
        self.assertEqual(notifs.count(), 3)

    def test_date_based_reminder_check_and_customer_isolation(self):
        vehicle = CustomerVehicle.objects.create(
            customer=self.customer_profile,
            make="Suzuki",
            model="Alto",
            year=2023,
            current_mileage=12000,
        )
        self._auth(self.customer_user)

        # Validation rejects reminder with no target
        no_target = self.client.post(
            "/api/customers/reminders/",
            {"vehicle": vehicle.id, "title": "Invalid Reminder"},
            format="json",
        )
        self.assertEqual(no_target.status_code, status.HTTP_400_BAD_REQUEST)

        # Create date-based reminder due in 3 days
        due_soon_date = (timezone.localdate() + timedelta(days=3)).isoformat()
        rem_resp = self.client.post(
            "/api/customers/reminders/",
            {
                "vehicle": vehicle.id,
                "title": "Annual AC Inspection",
                "due_date": due_soon_date,
            },
            format="json",
        )
        self.assertEqual(rem_resp.status_code, status.HTTP_201_CREATED)
        rem_id = rem_resp.data["id"]

        check_resp = self.client.post(
            "/api/customers/reminders/check/",
            {"vehicle": vehicle.id},
            format="json",
        )
        self.assertEqual(check_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(check_resp.data["due_or_overdue_count"], 1)
        self.assertEqual(check_resp.data["reminders"][0]["status"], "DUE")

        # Another customer cannot view, complete, or create reminder on this vehicle
        self._auth(self.other_customer_user)
        self.assertEqual(
            self.client.get(f"/api/customers/reminders/{rem_id}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.post(
                f"/api/customers/reminders/{rem_id}/complete/",
                {},
                format="json",
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.post(
                "/api/customers/reminders/",
                {"vehicle": vehicle.id, "title": "Hack", "interval_km": 1000},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
