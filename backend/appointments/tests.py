
from datetime import timedelta

from django.utils import timezone

from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from customers.models import CustomerProfile, CustomerVehicle
from workshops.models import Workshop, WorkshopBranch, WorkshopService
from staff.models import BranchStaff
from notifications.models import Notification

from .models import (
    Appointment,
    AppointmentAlternative,
    AppointmentStatusHistory,
)


class AppointmentAPITests(APITestCase):

    def setUp(self):
        self.customer = User.objects.create_user(
            username="appointment_customer",
            email="appointment_customer@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )
        self.other_customer = User.objects.create_user(
            username="other_appointment_customer",
            email="other_appointment_customer@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )
        self.owner = User.objects.create_user(
            username="appointment_owner",
            email="appointment_owner@example.com",
            password="TestPass123!",
            role="WORKSHOP_OWNER",
        )
        self.other_owner = User.objects.create_user(
            username="other_appointment_owner",
            email="other_appointment_owner@example.com",
            password="TestPass123!",
            role="WORKSHOP_OWNER",
        )
        self.admin = User.objects.create_user(
            username="appointment_admin",
            email="appointment_admin@example.com",
            password="TestPass123!",
            role="ADMIN",
        )
        self.mechanic_user = User.objects.create_user(
            username="appointment_mechanic",
            email="appointment_mechanic@example.com",
            password="TestPass123!",
            role="MECHANIC",
        )
        self.other_mechanic_user = User.objects.create_user(
            username="other_appointment_mechanic",
            email="other_appointment_mechanic@example.com",
            password="TestPass123!",
            role="MECHANIC",
        )
        self.receptionist = User.objects.create_user(
            username="appointment_receptionist",
            email="appointment_receptionist@example.com",
            password="TestPass123!",
            role="CUSTOMER",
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
            registration_number="ABC-123",
        )
        self.other_vehicle = CustomerVehicle.objects.create(
            customer=self.other_customer_profile,
            make="Honda",
            model="Civic",
            year=2023,
            registration_number="XYZ-456",
        )

        self.workshop = Workshop.objects.create(
            owner=self.owner,
            name="Appointment Test Workshop",
        )
        self.other_workshop = Workshop.objects.create(
            owner=self.other_owner,
            name="Other Appointment Workshop",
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
            description="Service at another branch.",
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
        self.receptionist_membership = BranchStaff.objects.create(
            branch=self.branch,
            user=self.receptionist,
            position=BranchStaff.Position.RECEPTIONIST,
        )

    def future_datetime(self, days=3):
        return (timezone.now() + timedelta(days=days)).isoformat()

    def create_appointment(
        self,
        customer=None,
        vehicle=None,
        branch=None,
        service=None,
        assigned_mechanic=None,
        appointment_status=Appointment.Status.PENDING,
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

    def assert_notification(
        self,
        recipient,
        title,
        notification_type=Notification.NotificationType.APPOINTMENT,
    ):
        self.assertTrue(
            Notification.objects.filter(
                recipient=recipient,
                notification_type=notification_type,
                title=title,
            ).exists(),
            msg=(
                f"Expected notification '{title}' "
                f"was not created for {recipient.username}."
            ),
        )

    def test_customer_can_create_appointment(self):
        self.client.force_authenticate(user=self.customer)

        response = self.client.post(
            "/api/appointments/",
            {
                "branch": self.branch.id,
                "vehicle": self.vehicle.id,
                "service": self.service.id,
                "preferred_datetime": self.future_datetime(),
                "customer_notes": "Please inspect my vehicle.",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(response.data["status"], "PENDING")

        appointment = Appointment.objects.get(
            customer=self.customer_profile
        )
        self.assertEqual(appointment.branch, self.branch)
        self.assertEqual(appointment.vehicle, self.vehicle)

        self.assertTrue(
            AppointmentStatusHistory.objects.filter(
                appointment=appointment,
                new_status=Appointment.Status.PENDING,
            ).exists()
        )

        self.assert_notification(
            self.owner,
            "New appointment requested",
        )

    def test_customer_cannot_book_another_customers_vehicle(self):
        self.client.force_authenticate(user=self.customer)

        response = self.client.post(
            "/api/appointments/",
            {
                "branch": self.branch.id,
                "vehicle": self.other_vehicle.id,
                "service": self.service.id,
                "preferred_datetime": self.future_datetime(),
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_customer_cannot_book_service_from_another_branch(self):
        self.client.force_authenticate(user=self.customer)

        response = self.client.post(
            "/api/appointments/",
            {
                "branch": self.branch.id,
                "vehicle": self.vehicle.id,
                "service": self.other_service.id,
                "preferred_datetime": self.future_datetime(),
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_customer_can_only_list_own_appointments(self):
        self.create_appointment()
        self.create_appointment(
            customer=self.other_customer_profile,
            vehicle=self.other_vehicle,
        )

        self.client.force_authenticate(user=self.customer)

        response = self.client.get("/api/appointments/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_customer_can_view_own_appointment(self):
        appointment = self.create_appointment()
        self.client.force_authenticate(user=self.customer)

        response = self.client.get(
            f"/api/appointments/{appointment.id}/"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], appointment.id)

    def test_customer_cannot_view_another_customers_appointment(self):
        appointment = self.create_appointment(
            customer=self.other_customer_profile,
            vehicle=self.other_vehicle,
        )
        self.client.force_authenticate(user=self.customer)

        response = self.client.get(
            f"/api/appointments/{appointment.id}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_workshop_owner_can_list_own_branch_appointments(self):
        self.create_appointment()
        self.create_appointment(
            branch=self.other_branch,
            service=self.other_service,
        )

        self.client.force_authenticate(user=self.owner)

        response = self.client.get("/api/appointments/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_other_workshop_owner_cannot_view_appointment(self):
        appointment = self.create_appointment()
        self.client.force_authenticate(user=self.other_owner)

        response = self.client.get(
            f"/api/appointments/{appointment.id}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_receptionist_can_list_branch_appointments(self):
        self.create_appointment()
        self.client.force_authenticate(user=self.receptionist)

        response = self.client.get("/api/appointments/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_receptionist_can_confirm_branch_appointment(self):
        appointment = self.create_appointment()
        self.client.force_authenticate(user=self.receptionist)

        response = self.client.post(
            f"/api/appointments/{appointment.id}/confirm/",
            {"scheduled_datetime": self.future_datetime()},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        appointment.refresh_from_db()
        self.assertEqual(
            appointment.status,
            Appointment.Status.CONFIRMED,
        )

        self.assert_notification(
            self.customer,
            "Appointment confirmed",
        )

    def test_staff_from_another_branch_cannot_manage_appointment(self):
        other_staff_user = User.objects.create_user(
            username="other_branch_receptionist",
            email="other_branch_receptionist@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )
        BranchStaff.objects.create(
            branch=self.other_branch,
            user=other_staff_user,
            position=BranchStaff.Position.RECEPTIONIST,
        )

        appointment = self.create_appointment()
        self.client.force_authenticate(user=other_staff_user)

        response = self.client.post(
            f"/api/appointments/{appointment.id}/confirm/",
            {"scheduled_datetime": self.future_datetime()},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_workshop_owner_can_confirm_appointment(self):
        appointment = self.create_appointment()
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            f"/api/appointments/{appointment.id}/confirm/",
            {"scheduled_datetime": self.future_datetime()},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        appointment.refresh_from_db()
        self.assertEqual(
            appointment.status,
            Appointment.Status.CONFIRMED,
        )
        self.assertIsNotNone(appointment.scheduled_datetime)

        self.assert_notification(
            self.customer,
            "Appointment confirmed",
        )

    def test_admin_can_confirm_appointment(self):
        appointment = self.create_appointment()
        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            f"/api/appointments/{appointment.id}/confirm/",
            {"scheduled_datetime": self.future_datetime()},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        appointment.refresh_from_db()
        self.assertEqual(
            appointment.status,
            Appointment.Status.CONFIRMED,
        )

        self.assert_notification(
            self.customer,
            "Appointment confirmed",
        )

    def test_cannot_confirm_non_pending_appointment(self):
        appointment = self.create_appointment(
            appointment_status=Appointment.Status.CONFIRMED,
        )
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            f"/api/appointments/{appointment.id}/confirm/",
            {"scheduled_datetime": self.future_datetime()},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_workshop_owner_can_reject_appointment_with_reason(self):
        appointment = self.create_appointment()
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            f"/api/appointments/{appointment.id}/reject/",
            {"reason": "Workshop is fully booked."},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        appointment.refresh_from_db()
        self.assertEqual(
            appointment.status,
            Appointment.Status.REJECTED,
        )
        self.assertEqual(
            appointment.rejection_reason,
            "Workshop is fully booked.",
        )

        self.assert_notification(
            self.customer,
            "Appointment rejected",
        )

    def test_rejection_requires_reason(self):
        appointment = self.create_appointment()
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            f"/api/appointments/{appointment.id}/reject/",
            {"reason": ""},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_customer_can_cancel_own_pending_appointment(self):
        appointment = self.create_appointment()
        self.client.force_authenticate(user=self.customer)

        response = self.client.post(
            f"/api/appointments/{appointment.id}/cancel/",
            {"reason": "Plans changed."},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        appointment.refresh_from_db()
        self.assertEqual(
            appointment.status,
            Appointment.Status.CANCELLED,
        )
        self.assertEqual(
            appointment.cancellation_reason,
            "Plans changed.",
        )

        self.assert_notification(
            self.owner,
            "Appointment cancelled",
        )

    def test_workshop_owner_can_cancel_appointment_and_notify_customer(self):
        appointment = self.create_appointment()
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            f"/api/appointments/{appointment.id}/cancel/",
            {"reason": "Workshop unavailable."},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        appointment.refresh_from_db()

        self.assertEqual(
            appointment.status,
            Appointment.Status.CANCELLED,
        )

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.customer,
                notification_type=Notification.NotificationType.APPOINTMENT,
                title="Appointment cancelled",
                message__icontains="cancelled by the workshop",
            ).exists()
        )

    def test_customer_cannot_cancel_another_customers_appointment(self):
        appointment = self.create_appointment(
            customer=self.other_customer_profile,
            vehicle=self.other_vehicle,
        )
        self.client.force_authenticate(user=self.customer)

        response = self.client.post(
            f"/api/appointments/{appointment.id}/cancel/",
            {"reason": "Cancel attempt."},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        appointment.refresh_from_db()
        self.assertNotEqual(
            appointment.status,
            Appointment.Status.CANCELLED,
        )

    def test_workshop_owner_can_propose_alternative_time(self):
        appointment = self.create_appointment()
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            f"/api/appointments/{appointment.id}/alternatives/",
            {"proposed_datetime": self.future_datetime(days=5)},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        appointment.refresh_from_db()
        self.assertEqual(
            appointment.status,
            Appointment.Status.CUSTOMER_RESPONSE_REQUIRED,
        )
        self.assertTrue(
            AppointmentAlternative.objects.filter(
                appointment=appointment,
                response_status=(
                    AppointmentAlternative.ResponseStatus.PENDING
                ),
            ).exists()
        )

        self.assert_notification(
            self.customer,
            "Alternative appointment time proposed",
        )

    def test_customer_can_accept_alternative_time(self):
        appointment = self.create_appointment(
            appointment_status=(
                Appointment.Status.CUSTOMER_RESPONSE_REQUIRED
            ),
        )
        alternative_datetime = timezone.now() + timedelta(days=6)

        alternative = AppointmentAlternative.objects.create(
            appointment=appointment,
            proposed_datetime=alternative_datetime,
            proposed_by=self.owner,
        )

        self.client.force_authenticate(user=self.customer)

        response = self.client.post(
            (
                f"/api/appointments/{appointment.id}/alternatives/"
                f"{alternative.id}/respond/"
            ),
            {"decision": "ACCEPT", "note": "That time works."},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        appointment.refresh_from_db()
        alternative.refresh_from_db()

        self.assertEqual(
            appointment.status,
            Appointment.Status.CONFIRMED,
        )
        self.assertEqual(
            alternative.response_status,
            AppointmentAlternative.ResponseStatus.ACCEPTED,
        )
        self.assertEqual(
            appointment.scheduled_datetime,
            alternative_datetime,
        )

        self.assert_notification(
            self.owner,
            "Alternative time accepted",
        )

    def test_customer_can_decline_alternative_time(self):
        appointment = self.create_appointment(
            appointment_status=(
                Appointment.Status.CUSTOMER_RESPONSE_REQUIRED
            ),
        )
        alternative = AppointmentAlternative.objects.create(
            appointment=appointment,
            proposed_datetime=timezone.now() + timedelta(days=6),
            proposed_by=self.owner,
        )

        self.client.force_authenticate(user=self.customer)

        response = self.client.post(
            (
                f"/api/appointments/{appointment.id}/alternatives/"
                f"{alternative.id}/respond/"
            ),
            {"decision": "DECLINE", "note": "That time is not suitable."},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        appointment.refresh_from_db()
        alternative.refresh_from_db()

        self.assertEqual(
            appointment.status,
            Appointment.Status.PENDING,
        )
        self.assertEqual(
            alternative.response_status,
            AppointmentAlternative.ResponseStatus.DECLINED,
        )

        self.assert_notification(
            self.owner,
            "Alternative time declined",
        )

    def test_workshop_owner_can_assign_mechanic(self):
        appointment = self.create_appointment(
            appointment_status=Appointment.Status.CONFIRMED,
        )
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            f"/api/appointments/{appointment.id}/assign-mechanic/",
            {"mechanic_id": self.mechanic_membership.id},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        appointment.refresh_from_db()
        self.assertEqual(
            appointment.assigned_mechanic,
            self.mechanic_membership,
        )

        self.assert_notification(
            self.mechanic_user,
            "Appointment assigned",
            Notification.NotificationType.MECHANIC_ASSIGNMENT,
        )

    def test_mechanic_can_only_list_assigned_appointments(self):
        self.create_appointment(
            assigned_mechanic=self.mechanic_membership,
        )
        self.create_appointment(
            assigned_mechanic=self.other_mechanic_membership,
        )

        self.client.force_authenticate(user=self.mechanic_user)

        response = self.client.get("/api/appointments/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_mechanic_cannot_view_unassigned_appointment(self):
        appointment = self.create_appointment(
            assigned_mechanic=self.other_mechanic_membership,
        )
        self.client.force_authenticate(user=self.mechanic_user)

        response = self.client.get(
            f"/api/appointments/{appointment.id}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_mechanic_cannot_confirm_appointment(self):
        appointment = self.create_appointment()
        self.client.force_authenticate(user=self.mechanic_user)

        response = self.client.post(
            f"/api/appointments/{appointment.id}/confirm/",
            {"scheduled_datetime": self.future_datetime()},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_assigned_mechanic_can_start_appointment(self):
        appointment = self.create_appointment(
            appointment_status=Appointment.Status.CONFIRMED,
            assigned_mechanic=self.mechanic_membership,
        )
        self.client.force_authenticate(user=self.mechanic_user)

        response = self.client.post(
            f"/api/appointments/{appointment.id}/start/",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        appointment.refresh_from_db()
        self.assertEqual(
            appointment.status,
            Appointment.Status.IN_PROGRESS,
        )

        self.assert_notification(
            self.customer,
            "Work started",
        )

    def test_assigned_mechanic_can_complete_appointment(self):
        appointment = self.create_appointment(
            appointment_status=Appointment.Status.IN_PROGRESS,
            assigned_mechanic=self.mechanic_membership,
        )
        self.client.force_authenticate(user=self.mechanic_user)

        response = self.client.post(
            f"/api/appointments/{appointment.id}/complete/",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        appointment.refresh_from_db()
        self.assertEqual(
            appointment.status,
            Appointment.Status.COMPLETED,
        )

        self.assert_notification(
            self.customer,
            "Appointment completed",
        )

    def test_unassigned_mechanic_cannot_start_appointment(self):
        appointment = self.create_appointment(
            appointment_status=Appointment.Status.CONFIRMED,
            assigned_mechanic=self.other_mechanic_membership,
        )
        self.client.force_authenticate(user=self.mechanic_user)

        response = self.client.post(
            f"/api/appointments/{appointment.id}/start/",
            {},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_status_changes_are_recorded(self):
        appointment = self.create_appointment()
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            f"/api/appointments/{appointment.id}/confirm/",
            {"scheduled_datetime": self.future_datetime()},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        history = AppointmentStatusHistory.objects.filter(
            appointment=appointment
        ).latest("created_at")

        self.assertEqual(
            history.previous_status,
            Appointment.Status.PENDING,
        )
        self.assertEqual(
            history.new_status,
            Appointment.Status.CONFIRMED,
        )
        self.assertEqual(history.changed_by, self.owner)

    def test_customer_cannot_create_appointment_without_profile(self):
        customer_without_profile = User.objects.create_user(
            username="no_profile_customer",
            email="no_profile_customer@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )
        self.client.force_authenticate(user=customer_without_profile)

        response = self.client.post(
            "/api/appointments/",
            {
                "branch": self.branch.id,
                "vehicle": self.vehicle.id,
                "service": self.service.id,
                "preferred_datetime": self.future_datetime(),
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )
