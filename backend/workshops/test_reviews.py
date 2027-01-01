from datetime import timedelta

from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from appointments.models import Appointment
from customers.models import CustomerProfile, CustomerVehicle
from repairs.models import RepairJob
from workshops.models import (
    Workshop,
    WorkshopBranch,
    WorkshopReview,
    WorkshopService,
)


class WorkshopReviewAPITests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="rev_admin",
            email="rev_admin@example.com",
            password="TestPass123!",
            role="ADMIN",
        )
        self.owner = User.objects.create_user(
            username="rev_owner",
            email="rev_owner@example.com",
            password="TestPass123!",
            role="WORKSHOP_OWNER",
        )
        self.customer = User.objects.create_user(
            username="rev_customer",
            email="rev_customer@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )
        self.other_customer = User.objects.create_user(
            username="rev_other_customer",
            email="rev_other_customer@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )
        self.customer_profile = CustomerProfile.objects.create(user=self.customer)
        self.other_profile = CustomerProfile.objects.create(user=self.other_customer)

        self.vehicle = CustomerVehicle.objects.create(
            customer=self.customer_profile,
            make="Toyota",
            model="Corolla",
            year=2021,
            registration_number="REV-101",
        )
        self.workshop = Workshop.objects.create(
            owner=self.owner,
            name="Reviewable Workshop",
        )
        self.branch = WorkshopBranch.objects.create(
            workshop=self.workshop,
            name="Main Branch",
            address="Road 1",
            city="Islamabad",
            is_primary=True,
        )
        self.service = WorkshopService.objects.create(
            branch=self.branch,
            name="Brake Service",
            price="5500.00",
            estimated_duration_minutes=60,
        )
        self.completed_appt = Appointment.objects.create(
            customer=self.customer_profile,
            vehicle=self.vehicle,
            branch=self.branch,
            service=self.service,
            preferred_datetime=timezone.now() - timedelta(days=2),
            scheduled_datetime=timezone.now() - timedelta(days=2),
            status=Appointment.Status.COMPLETED,
        )
        self.pending_appt = Appointment.objects.create(
            customer=self.customer_profile,
            vehicle=self.vehicle,
            branch=self.branch,
            service=self.service,
            preferred_datetime=timezone.now() + timedelta(days=2),
            status=Appointment.Status.PENDING,
        )

    def test_eligible_customer_can_submit_review_and_average_rating_updates(self):
        self.client.force_authenticate(user=self.customer)
        res = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {
                "rating": 5,
                "comment": "Fast, honest, and clean brake service!",
            },
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["rating"], 5)
        self.assertEqual(res.data["appointment"], self.completed_appt.id)

        # Duplicate review for the same completed service experience is blocked
        dup = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {"rating": 4, "comment": "Trying to review twice"},
            format="json",
        )
        self.assertEqual(dup.status_code, status.HTTP_403_FORBIDDEN)

        # Public review endpoint returns accurate average_rating and review_count
        self.client.force_authenticate(user=None)
        pub = self.client.get(f"/api/workshops/public/{self.workshop.id}/reviews/")
        self.assertEqual(pub.status_code, status.HTTP_200_OK)
        self.assertEqual(pub.data["average_rating"], 5.0)
        self.assertEqual(pub.data["review_count"], 1)

        # Public workshop detail (authenticated customer discovery) also exposes rating summary
        self.client.force_authenticate(user=self.other_customer)
        ws_pub = self.client.get(f"/api/workshops/public/{self.workshop.id}/")
        self.assertEqual(ws_pub.status_code, status.HTTP_200_OK)
        self.assertEqual(ws_pub.data["average_rating"], 5.0)
        self.assertEqual(ws_pub.data["review_count"], 1)

    def test_ineligible_customer_and_non_customers_cannot_submit_review(self):
        # Customer with no completed service -> 403
        self.client.force_authenticate(user=self.other_customer)
        res_ineligible = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {"rating": 5, "comment": "Never visited"},
            format="json",
        )
        self.assertEqual(res_ineligible.status_code, status.HTTP_403_FORBIDDEN)

        # Customer referencing pending appointment -> 400
        self.client.force_authenticate(user=self.customer)
        res_pending = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {"appointment": self.pending_appt.id, "rating": 5},
            format="json",
        )
        self.assertEqual(res_pending.status_code, status.HTTP_400_BAD_REQUEST)

        # Workshop owner cannot review own workshop -> 403
        self.client.force_authenticate(user=self.owner)
        res_owner = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {"rating": 5, "comment": "Self review"},
            format="json",
        )
        self.assertEqual(res_owner.status_code, status.HTTP_403_FORBIDDEN)

    def test_rating_validation_and_edit_delete_policy(self):
        self.client.force_authenticate(user=self.customer)

        bad_low = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {"rating": 0, "comment": "Invalid"},
            format="json",
        )
        self.assertEqual(bad_low.status_code, status.HTTP_400_BAD_REQUEST)

        bad_high = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {"rating": 6, "comment": "Invalid"},
            format="json",
        )
        self.assertEqual(bad_high.status_code, status.HTTP_400_BAD_REQUEST)

        created = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {"rating": 4, "comment": "Good service"},
            format="json",
        )
        review_id = created.data["id"]

        # Author can edit
        edit_ok = self.client.patch(
            f"/api/workshops/reviews/{review_id}/",
            {"rating": 5, "comment": "Updated to 5 stars!"},
            format="json",
        )
        self.assertEqual(edit_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(edit_ok.data["rating"], 5)

        # Other customer & workshop owner cannot edit or delete
        self.client.force_authenticate(user=self.other_customer)
        self.assertEqual(
            self.client.patch(
                f"/api/workshops/reviews/{review_id}/",
                {"rating": 1},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.client.force_authenticate(user=self.owner)
        self.assertEqual(
            self.client.delete(f"/api/workshops/reviews/{review_id}/").status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Admin can moderate (delete) review
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(
            self.client.delete(f"/api/workshops/reviews/{review_id}/").status_code,
            status.HTTP_204_NO_CONTENT,
        )
        self.assertFalse(WorkshopReview.objects.filter(pk=review_id).exists())
