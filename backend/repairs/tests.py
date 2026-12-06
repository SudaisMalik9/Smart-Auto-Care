
from datetime import timedelta

from django.utils import timezone

from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from appointments.models import Appointment
from customers.models import CustomerProfile, CustomerVehicle
from notifications.models import Notification
from repairs.models import (
    RepairJob,
    RepairStatusHistory,
    RepairTask,
    RepairApproval,
)
from staff.models import BranchStaff
from workshops.models import Workshop, WorkshopBranch, WorkshopService


class RepairAPITests(APITestCase):

    def setUp(self):
        self.customer = User.objects.create_user(
            username="repair_customer",
            email="repair_customer@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )
        self.other_customer = User.objects.create_user(
            username="other_repair_customer",
            email="other_repair_customer@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )
        self.owner = User.objects.create_user(
            username="repair_owner",
            email="repair_owner@example.com",
            password="TestPass123!",
            role="WORKSHOP_OWNER",
        )
        self.other_owner = User.objects.create_user(
            username="other_repair_owner",
            email="other_repair_owner@example.com",
            password="TestPass123!",
            role="WORKSHOP_OWNER",
        )
        self.admin = User.objects.create_user(
            username="repair_admin",
            email="repair_admin@example.com",
            password="TestPass123!",
            role="ADMIN",
        )
        self.mechanic_user = User.objects.create_user(
            username="repair_mechanic",
            email="repair_mechanic@example.com",
            password="TestPass123!",
            role="MECHANIC",
        )
        self.other_mechanic_user = User.objects.create_user(
            username="other_repair_mechanic",
            email="other_repair_mechanic@example.com",
            password="TestPass123!",
            role="MECHANIC",
        )

        self.customer_profile = CustomerProfile.objects.create(
            user=self.customer,
            phone="03001234567",
            city="Lahore",
        )
        self.other_customer_profile = CustomerProfile.objects.create(
            user=self.other_customer,
        )

        self.vehicle = CustomerVehicle.objects.create(
            customer=self.customer_profile,
            make="Toyota",
            model="Corolla",
            year=2022,
            registration_number="REP-123",
        )
        self.other_vehicle = CustomerVehicle.objects.create(
            customer=self.other_customer_profile,
            make="Honda",
            model="Civic",
            year=2023,
            registration_number="REP-456",
        )

        self.workshop = Workshop.objects.create(
            owner=self.owner,
            name="Repair Test Workshop",
        )
        self.other_workshop = Workshop.objects.create(
            owner=self.other_owner,
            name="Other Repair Workshop",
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
            description="General vehicle maintenance.",
            price="2500.00",
            estimated_duration_minutes=60,
        )
        self.other_service = WorkshopService.objects.create(
            branch=self.other_branch,
            name="Other Service",
            price="3000.00",
            estimated_duration_minutes=90,
        )

        self.mechanic_membership = BranchStaff.objects.create(
            branch=self.branch,
            user=self.mechanic_user,
            position=BranchStaff.Position.MECHANIC,
        )
        self.other_mechanic_membership = BranchStaff.objects.create(
            branch=self.branch,
            user=self.other_mechanic_user,
            position=BranchStaff.Position.MECHANIC,
        )

        self.appointment = self.create_appointment()

    def create_appointment(
        self,
        customer=None,
        vehicle=None,
        branch=None,
        service=None,
        assigned_mechanic=None,
        appointment_status=Appointment.Status.CONFIRMED,
    ):
        return Appointment.objects.create(
            customer=customer or self.customer_profile,
            vehicle=vehicle or self.vehicle,
            branch=branch or self.branch,
            service=service or self.service,
            assigned_mechanic=assigned_mechanic,
            preferred_datetime=timezone.now() + timedelta(days=2),
            status=appointment_status,
            customer_notes="Please inspect my vehicle.",
        )

    def create_repair(self, appointment=None, assigned_mechanic=None):
        appointment = appointment or self.appointment

        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            "/api/repairs/",
            {
                "appointment_id": appointment.id,
                "customer_concern": "Engine noise.",
                "internal_notes": "Workshop-only inspection notes.",
                "assigned_mechanic": (
                    assigned_mechanic.id if assigned_mechanic else None
                ),
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data,
        )

        return RepairJob.objects.get(appointment=appointment)

    def test_workshop_owner_can_create_repair_from_confirmed_appointment(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            "/api/repairs/",
            {
                "appointment_id": self.appointment.id,
                "customer_concern": "Engine noise.",
                "internal_notes": "Check engine carefully.",
                "assigned_mechanic": self.mechanic_membership.id,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data,
        )

        repair_job = RepairJob.objects.get(appointment=self.appointment)

        self.assertEqual(
            repair_job.status,
            RepairJob.Status.VEHICLE_RECEIVED,
        )
        self.assertEqual(
            repair_job.assigned_mechanic,
            self.mechanic_membership,
        )

        self.appointment.refresh_from_db()
        self.assertEqual(
            self.appointment.status,
            Appointment.Status.IN_PROGRESS,
        )

        self.assertTrue(
            RepairStatusHistory.objects.filter(
                repair_job=repair_job,
                new_status=RepairJob.Status.VEHICLE_RECEIVED,
            ).exists()
        )

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.customer,
                notification_type=Notification.NotificationType.REPAIR_UPDATE,
            ).exists()
        )

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.mechanic_user,
                notification_type=Notification.NotificationType.MECHANIC_ASSIGNMENT,
            ).exists()
        )

    def test_admin_can_create_repair(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            "/api/repairs/",
            {"appointment_id": self.appointment.id},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data,
        )

    def test_customer_cannot_create_repair(self):
        self.client.force_authenticate(user=self.customer)

        response = self.client.post(
            "/api/repairs/",
            {"appointment_id": self.appointment.id},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_other_workshop_owner_cannot_create_repair(self):
        self.client.force_authenticate(user=self.other_owner)

        response = self.client.post(
            "/api/repairs/",
            {"appointment_id": self.appointment.id},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_duplicate_repair_for_appointment_is_rejected(self):
        self.create_repair()

        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            "/api/repairs/",
            {"appointment_id": self.appointment.id},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_customer_can_only_list_own_repairs(self):
        self.create_repair()

        other_appointment = self.create_appointment(
            customer=self.other_customer_profile,
            vehicle=self.other_vehicle,
        )
        self.create_repair(other_appointment)

        self.client.force_authenticate(user=self.customer)

        response = self.client.get("/api/repairs/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_customer_cannot_view_another_customers_repair(self):
        other_appointment = self.create_appointment(
            customer=self.other_customer_profile,
            vehicle=self.other_vehicle,
        )
        repair_job = self.create_repair(other_appointment)

        self.client.force_authenticate(user=self.customer)

        response = self.client.get(
            f"/api/repairs/{repair_job.id}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_customer_response_does_not_expose_internal_notes(self):
        repair_job = self.create_repair()

        self.client.force_authenticate(user=self.customer)

        response = self.client.get(
            f"/api/repairs/{repair_job.id}/"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotIn("internal_notes", response.data)

    def test_workshop_owner_can_update_repair_status(self):
        repair_job = self.create_repair()

        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            f"/api/repairs/{repair_job.id}/status/",
            {
                "status": RepairJob.Status.INSPECTION,
                "note": "Vehicle inspection started.",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data,
        )

        repair_job.refresh_from_db()
        self.assertEqual(
            repair_job.status,
            RepairJob.Status.INSPECTION,
        )

        self.assertTrue(
            RepairStatusHistory.objects.filter(
                repair_job=repair_job,
                new_status=RepairJob.Status.INSPECTION,
                changed_by=self.owner,
            ).exists()
        )

    def test_unassigned_mechanic_cannot_update_repair_status(self):
        repair_job = self.create_repair(
            assigned_mechanic=self.mechanic_membership,
        )

        self.client.force_authenticate(user=self.other_mechanic_user)

        response = self.client.post(
            f"/api/repairs/{repair_job.id}/status/",
            {"status": RepairJob.Status.IN_PROGRESS},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_workshop_owner_can_create_inspection_and_approval(self):
        repair_job = self.create_repair()

        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            f"/api/repairs/{repair_job.id}/inspections/",
            {
                "findings": "Brake pads are worn.",
                "recommended_work": "Replace front brake pads.",
                "estimated_cost": "8500.00",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data,
        )

        self.assertEqual(
            VehicleInspectionCount(repair_job),
            1,
        )

        approval = RepairApproval.objects.get(repair_job=repair_job)

        self.assertEqual(str(approval.amount), "8500.00")
        self.assertEqual(
            approval.decision,
            RepairApproval.Decision.PENDING,
        )

        repair_job.refresh_from_db()
        self.assertEqual(
            repair_job.status,
            RepairJob.Status.AWAITING_CUSTOMER_APPROVAL,
        )

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.customer,
                notification_type=Notification.NotificationType.CUSTOMER_APPROVAL,
            ).exists()
        )

    def test_customer_can_approve_inspection_estimate(self):
        repair_job = self.create_repair()

        inspection = repair_job.inspections.create(
            inspected_by=self.owner,
            findings="Battery needs replacement.",
            recommended_work="Replace battery.",
            estimated_cost="12000.00",
        )
        approval = RepairApproval.objects.create(
            repair_job=repair_job,
            inspection=inspection,
            amount="12000.00",
        )

        repair_job.status = RepairJob.Status.AWAITING_CUSTOMER_APPROVAL
        repair_job.save(update_fields=["status"])

        self.client.force_authenticate(user=self.customer)

        response = self.client.post(
            (
                f"/api/repairs/{repair_job.id}/"
                f"approvals/{approval.id}/respond/"
            ),
            {
                "decision": "APPROVED",
                "customer_note": "Please proceed.",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data,
        )

        approval.refresh_from_db()
        repair_job.refresh_from_db()

        self.assertEqual(
            approval.decision,
            RepairApproval.Decision.APPROVED,
        )
        self.assertEqual(
            repair_job.status,
            RepairJob.Status.IN_PROGRESS,
        )

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.owner,
                notification_type=Notification.NotificationType.CUSTOMER_APPROVAL,
            ).exists()
        )

    def test_customer_declining_estimate_does_not_cancel_repair(self):
        repair_job = self.create_repair()

        inspection = repair_job.inspections.create(
            inspected_by=self.owner,
            findings="Additional work required.",
            estimated_cost="5000.00",
        )
        approval = RepairApproval.objects.create(
            repair_job=repair_job,
            inspection=inspection,
            amount="5000.00",
        )

        repair_job.status = RepairJob.Status.AWAITING_CUSTOMER_APPROVAL
        repair_job.save(update_fields=["status"])

        self.client.force_authenticate(user=self.customer)

        response = self.client.post(
            (
                f"/api/repairs/{repair_job.id}/"
                f"approvals/{approval.id}/respond/"
            ),
            {
                "decision": "DECLINED",
                "customer_note": "I do not approve this additional work.",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data,
        )

        approval.refresh_from_db()
        repair_job.refresh_from_db()

        self.assertEqual(
            approval.decision,
            RepairApproval.Decision.DECLINED,
        )
        self.assertEqual(
            repair_job.status,
            RepairJob.Status.AWAITING_CUSTOMER_APPROVAL,
        )

    def test_workshop_owner_can_create_task_for_mechanic(self):
        repair_job = self.create_repair()

        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            f"/api/repairs/{repair_job.id}/tasks/",
            {
                "title": "Replace brake pads",
                "description": "Replace both front brake pads.",
                "assigned_mechanic": self.mechanic_membership.id,
                "estimated_minutes": 45,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data,
        )

        task = RepairTask.objects.get(repair_job=repair_job)

        self.assertEqual(
            task.assigned_mechanic,
            self.mechanic_membership,
        )

    def test_mechanic_can_update_assigned_task_status(self):
        repair_job = self.create_repair()

        task = RepairTask.objects.create(
            repair_job=repair_job,
            title="Replace brake pads",
            assigned_mechanic=self.mechanic_membership,
        )

        self.client.force_authenticate(user=self.mechanic_user)

        response = self.client.patch(
            f"/api/repairs/{repair_job.id}/tasks/{task.id}/",
            {"status": RepairTask.Status.COMPLETED},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data,
        )

        task.refresh_from_db()

        self.assertEqual(
            task.status,
            RepairTask.Status.COMPLETED,
        )
        self.assertIsNotNone(task.completed_at)

    def test_mechanic_cannot_change_task_assignment(self):
        repair_job = self.create_repair()

        task = RepairTask.objects.create(
            repair_job=repair_job,
            title="Replace brake pads",
            assigned_mechanic=self.mechanic_membership,
        )

        self.client.force_authenticate(user=self.mechanic_user)

        response = self.client.patch(
            f"/api/repairs/{repair_job.id}/tasks/{task.id}/",
            {"assigned_mechanic": self.other_mechanic_membership.id},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        task.refresh_from_db()
        self.assertEqual(
            task.assigned_mechanic,
            self.mechanic_membership,
        )


def VehicleInspectionCount(repair_job):
    return repair_job.inspections.count()
