from datetime import time, timedelta

from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from assistance.models import AssistanceCategory
from customers.models import CustomerProfile, CustomerVehicle
from notifications.models import DeviceToken, Notification, PushDeliveryLog
from staff.models import BranchStaff, MechanicProfile
from workshops.models import (
    BranchOperatingHours,
    Workshop,
    WorkshopBranch,
    WorkshopDepartment,
    WorkshopService,
)


class EndToEndWorkflowPushNotificationTests(APITestCase):
    """
    Verifies the complete Smart Auto Care backend lifecycle with
    automatic push delivery across all roles:
    Discovery -> Slots -> Booking -> Confirm & Assign -> Repair & Inspection
    -> Customer Approval -> Task Completion -> Invoice & Cash Payment
    -> Chat -> Roadside Assistance.
    """

    def setUp(self):
        self.owner = User.objects.create_user(
            username="e2e_owner",
            email="e2e_owner@example.com",
            password="StrongPassword!123",
            role=User.Role.WORKSHOP_OWNER,
        )
        self.mechanic = User.objects.create_user(
            username="e2e_mechanic",
            email="e2e_mechanic@example.com",
            password="StrongPassword!123",
            role=User.Role.MECHANIC,
        )
        self.customer = User.objects.create_user(
            username="e2e_customer",
            email="e2e_customer@example.com",
            password="StrongPassword!123",
            role=User.Role.CUSTOMER,
        )

        self.customer_profile = CustomerProfile.objects.create(
            user=self.customer,
            phone="03001234567",
            city="Islamabad",
        )
        self.vehicle = CustomerVehicle.objects.create(
            customer=self.customer_profile,
            make="Toyota",
            model="Corolla",
            year=2023,
            registration_number="ICT-909",
        )

        self.workshop = Workshop.objects.create(
            owner=self.owner,
            name="Smart Care Central",
            description="End-to-end test workshop",
            email="central@example.com",
            phone="03009998888",
        )
        self.branch = WorkshopBranch.objects.create(
            workshop=self.workshop,
            name="F-10 Branch",
            address="F-10 Markaz",
            city="Islamabad",
            is_primary=True,
        )
        self.department = WorkshopDepartment.objects.create(
            branch=self.branch,
            name="General Service",
        )
        self.service = WorkshopService.objects.create(
            branch=self.branch,
            department=self.department,
            name="Full Tune-Up",
            price="5000.00",
            estimated_duration_minutes=60,
        )

        self.mechanic_profile = MechanicProfile.objects.create(
            user=self.mechanic,
            experience_years=5,
            is_available=True,
        )
        self.branch_mechanic = BranchStaff.objects.create(
            branch=self.branch,
            user=self.mechanic,
            position=BranchStaff.Position.MECHANIC,
            is_active=True,
        )
        self.branch_mechanic.departments.add(self.department)

        self.target_date = timezone.localdate() + timedelta(days=2)
        BranchOperatingHours.objects.create(
            branch=self.branch,
            weekday=self.target_date.weekday(),
            is_closed=False,
            opening_time=time(9, 0),
            closing_time=time(17, 0),
        )

        self.owner_device = DeviceToken.objects.create(
            user=self.owner,
            token="e2e_owner_web_token",
            platform=DeviceToken.Platform.WEB,
        )
        self.mechanic_device = DeviceToken.objects.create(
            user=self.mechanic,
            token="e2e_mechanic_android_token",
            platform=DeviceToken.Platform.ANDROID,
        )
        self.customer_device = DeviceToken.objects.create(
            user=self.customer,
            token="e2e_customer_android_token",
            platform=DeviceToken.Platform.ANDROID,
        )

    @override_settings(PUSH_NOTIFICATION_BACKEND="console")
    def test_full_booking_repair_invoice_and_push_workflow(self):
        # 1. Customer discovers workshop and checks available slots.
        self.client.force_authenticate(user=self.customer)
        workshops_res = self.client.get("/api/workshops/public/?city=Islamabad")
        self.assertEqual(workshops_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(workshops_res.data), 1)

        slots_res = self.client.get(
            f"/api/workshops/public/branches/{self.branch.id}/available-slots/"
            f"?date={self.target_date.isoformat()}&service={self.service.id}"
        )
        self.assertEqual(slots_res.status_code, status.HTTP_200_OK)
        self.assertGreater(len(slots_res.data["slots"]), 0)
        chosen_slot = slots_res.data["slots"][0]["start_datetime"]

        # 2. Customer books appointment -> Owner gets push notification.
        with self.captureOnCommitCallbacks(execute=True):
            booking_res = self.client.post(
                "/api/appointments/",
                {
                    "branch": self.branch.id,
                    "vehicle": self.vehicle.id,
                    "service": self.service.id,
                    "preferred_datetime": chosen_slot,
                    "customer_notes": "Engine feels rough.",
                },
                format="json",
            )
        self.assertEqual(booking_res.status_code, status.HTTP_201_CREATED)
        appointment_id = booking_res.data["id"]

        self.assertTrue(
            PushDeliveryLog.objects.filter(
                device_token=self.owner_device,
                notification__title="New appointment requested",
                status=PushDeliveryLog.Status.SENT,
            ).exists()
        )

        # 3. Workshop Owner confirms appointment & assigns mechanic -> Customer + Mechanic pushed.
        self.client.force_authenticate(user=self.owner)
        with self.captureOnCommitCallbacks(execute=True):
            confirm_res = self.client.post(
                f"/api/appointments/{appointment_id}/confirm/",
                {"scheduled_datetime": chosen_slot},
                format="json",
            )
            assign_res = self.client.post(
                f"/api/appointments/{appointment_id}/assign-mechanic/",
                {"mechanic_id": self.branch_mechanic.id},
                format="json",
            )
        self.assertEqual(confirm_res.status_code, status.HTTP_200_OK)
        self.assertEqual(assign_res.status_code, status.HTTP_200_OK)

        self.assertTrue(
            PushDeliveryLog.objects.filter(
                device_token=self.customer_device,
                notification__title="Appointment confirmed",
                status=PushDeliveryLog.Status.SENT,
            ).exists()
        )
        self.assertTrue(
            PushDeliveryLog.objects.filter(
                device_token=self.mechanic_device,
                notification__notification_type=(
                    Notification.NotificationType.MECHANIC_ASSIGNMENT
                ),
                status=PushDeliveryLog.Status.SENT,
            ).exists()
        )

        # 4. Workshop creates repair job + inspection + task -> Customer & Mechanic pushed.
        with self.captureOnCommitCallbacks(execute=True):
            repair_res = self.client.post(
                "/api/repairs/",
                {
                    "appointment_id": appointment_id,
                    "customer_concern": "Rough idle",
                    "assigned_mechanic": self.branch_mechanic.id,
                },
                format="json",
            )
        self.assertEqual(repair_res.status_code, status.HTTP_201_CREATED)
        repair_id = repair_res.data["id"]

        with self.captureOnCommitCallbacks(execute=True):
            inspection_res = self.client.post(
                f"/api/repairs/{repair_id}/inspections/",
                {
                    "summary": "Spark plugs worn",
                    "findings": "Replace 4 spark plugs",
                    "recommended_work": "Spark plug replacement",
                    "estimated_cost": "6500.00",
                },
                format="json",
            )
        self.assertEqual(inspection_res.status_code, status.HTTP_201_CREATED)
        approval_id = inspection_res.data["approval"]["id"]

        self.assertTrue(
            PushDeliveryLog.objects.filter(
                device_token=self.customer_device,
                notification__notification_type=(
                    Notification.NotificationType.CUSTOMER_APPROVAL
                ),
                status=PushDeliveryLog.Status.SENT,
            ).exists()
        )

        # 5. Customer approves estimate -> Owner pushed.
        self.client.force_authenticate(user=self.customer)
        with self.captureOnCommitCallbacks(execute=True):
            approve_res = self.client.post(
                f"/api/repairs/{repair_id}/approvals/{approval_id}/respond/",
                {"decision": "APPROVED", "customer_note": "Go ahead"},
                format="json",
            )
        self.assertEqual(approve_res.status_code, status.HTTP_200_OK)
        self.assertTrue(
            PushDeliveryLog.objects.filter(
                device_token=self.owner_device,
                notification__title="Repair work approved",
                status=PushDeliveryLog.Status.SENT,
            ).exists()
        )

        # 6. Workshop creates task, Mechanic completes task -> Owner pushed.
        self.client.force_authenticate(user=self.owner)
        with self.captureOnCommitCallbacks(execute=True):
            task_res = self.client.post(
                f"/api/repairs/{repair_id}/tasks/",
                {
                    "title": "Replace spark plugs",
                    "assigned_mechanic": self.branch_mechanic.id,
                },
                format="json",
            )
        self.assertEqual(task_res.status_code, status.HTTP_201_CREATED)
        task_id = task_res.data["id"]

        self.client.force_authenticate(user=self.mechanic)
        with self.captureOnCommitCallbacks(execute=True):
            complete_task_res = self.client.patch(
                f"/api/repairs/{repair_id}/tasks/{task_id}/",
                {"status": "COMPLETED"},
                format="json",
            )
        self.assertEqual(complete_task_res.status_code, status.HTTP_200_OK)
        self.assertTrue(
            PushDeliveryLog.objects.filter(
                device_token=self.owner_device,
                notification__title="Repair task completed",
                status=PushDeliveryLog.Status.SENT,
            ).exists()
        )

        # 7. Workshop completes repair, creates invoice, records cash payment -> Customer pushed.
        self.client.force_authenticate(user=self.owner)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(
                f"/api/repairs/{repair_id}/status/",
                {"status": "READY_FOR_PICKUP", "note": "Done"},
                format="json",
            )
            invoice_res = self.client.post(
                "/api/billing/invoices/",
                {
                    "repair_job_id": repair_id,
                    "items": [
                        {
                            "item_type": "LABOR",
                            "description": "Tune-up labor",
                            "quantity": 1,
                            "unit_price": "2500.00",
                        },
                        {
                            "item_type": "PART",
                            "description": "Spark plugs set",
                            "quantity": 1,
                            "unit_price": "4000.00",
                        },
                    ],
                },
                format="json",
            )
        self.assertEqual(invoice_res.status_code, status.HTTP_201_CREATED)
        invoice_id = invoice_res.data["id"]

        with self.captureOnCommitCallbacks(execute=True):
            pay_res = self.client.post(
                f"/api/billing/invoices/{invoice_id}/payments/",
                {"amount": "6500.00", "notes": "Paid in cash"},
                format="json",
            )
        self.assertEqual(pay_res.status_code, status.HTTP_201_CREATED)

        self.assertTrue(
            PushDeliveryLog.objects.filter(
                device_token=self.customer_device,
                notification__notification_type=Notification.NotificationType.INVOICE,
                status=PushDeliveryLog.Status.SENT,
            ).exists()
        )
        self.assertTrue(
            PushDeliveryLog.objects.filter(
                device_token=self.customer_device,
                notification__notification_type=Notification.NotificationType.PAYMENT,
                status=PushDeliveryLog.Status.SENT,
            ).exists()
        )

    @override_settings(PUSH_NOTIFICATION_BACKEND="console")
    def test_roadside_assistance_notifies_available_branch_mechanics_and_chat_start(self):
        category, _ = AssistanceCategory.objects.get_or_create(
            name="Flat Tire",
            defaults={"description": "Tire replacement"},
        )

        self.client.force_authenticate(user=self.customer)
        with self.captureOnCommitCallbacks(execute=True):
            create_res = self.client.post(
                "/api/assistance/requests/",
                {
                    "category": category.id,
                    "vehicle": self.vehicle.id,
                    "description": "Flat tire on Kashmir Highway near F-10",
                },
                format="json",
            )
            self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
            req_id = create_res.data["id"]

            req_mech_res = self.client.post(
                f"/api/assistance/requests/{req_id}/request-mechanic/",
                {"branch": self.branch.id},
                format="json",
            )
            self.assertEqual(req_mech_res.status_code, status.HTTP_200_OK)

        self.assertTrue(
            PushDeliveryLog.objects.filter(
                device_token=self.owner_device,
                notification__title="New roadside assistance request",
                status=PushDeliveryLog.Status.SENT,
            ).exists()
        )
        self.assertTrue(
            PushDeliveryLog.objects.filter(
                device_token=self.mechanic_device,
                notification__title="Roadside assistance needed",
                status=PushDeliveryLog.Status.SENT,
            ).exists()
        )

        # Customer starts a new chat conversation -> Owner pushed.
        with self.captureOnCommitCallbacks(execute=True):
            conv_res = self.client.post(
                "/api/chat/conversations/",
                {"branch": self.branch.id, "subject": "Roadside ETA"},
                format="json",
            )
        self.assertEqual(conv_res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(
            PushDeliveryLog.objects.filter(
                device_token=self.owner_device,
                notification__title="New customer conversation",
                status=PushDeliveryLog.Status.SENT,
            ).exists()
        )
