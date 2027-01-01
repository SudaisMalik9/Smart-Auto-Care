from datetime import timedelta

from django.core.exceptions import ValidationError as DjangoValidationError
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

    def _create_completed_repair(self, appointment):
        return RepairJob.objects.create(
            appointment=appointment,
            branch=appointment.branch,
            vehicle=appointment.vehicle,
            customer=appointment.customer,
            status=RepairJob.Status.COMPLETED,
            completed_at=timezone.now() - timedelta(days=1),
        )

    def test_duplicate_review_blocked_across_appointment_and_linked_repair_job(self):
        repair_job = self._create_completed_repair(self.completed_appt)
        self.client.force_authenticate(user=self.customer)

        first = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {"appointment": self.completed_appt.id, "rating": 5, "comment": "Great"},
            format="json",
        )
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(first.data["appointment"], self.completed_appt.id)
        self.assertEqual(first.data["repair_job"], repair_job.id)

        second_via_job = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {"repair_job": repair_job.id, "rating": 1, "comment": "Duplicate via job"},
            format="json",
        )
        self.assertEqual(second_via_job.status_code, status.HTTP_400_BAD_REQUEST)

        third_auto = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {"rating": 2, "comment": "Duplicate via auto-match"},
            format="json",
        )
        self.assertEqual(third_auto.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(WorkshopReview.objects.filter(workshop=self.workshop).count(), 1)

    def test_duplicate_review_blocked_across_repair_job_first_then_appointment(self):
        repair_job = self._create_completed_repair(self.completed_appt)
        self.client.force_authenticate(user=self.customer)

        first = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {"repair_job": repair_job.id, "rating": 5, "comment": "Solid repair"},
            format="json",
        )
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(first.data["appointment"], self.completed_appt.id)
        self.assertEqual(first.data["repair_job"], repair_job.id)

        second_via_appt = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {
                "appointment": self.completed_appt.id,
                "rating": 2,
                "comment": "Duplicate via appointment",
            },
            format="json",
        )
        self.assertEqual(second_via_appt.status_code, status.HTTP_400_BAD_REQUEST)

        third_auto = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {"rating": 3, "comment": "Duplicate via auto-match"},
            format="json",
        )
        self.assertEqual(third_auto.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(WorkshopReview.objects.filter(workshop=self.workshop).count(), 1)

    def test_existing_partial_review_blocks_cross_record_duplicate_in_both_directions(self):
        repair_job = self._create_completed_repair(self.completed_appt)
        self.client.force_authenticate(user=self.customer)

        # Case A: Existing review linked only to appointment (repair_job=None)
        partial_appt_review = WorkshopReview.objects.create(
            workshop=self.workshop,
            branch=self.branch,
            customer=self.customer_profile,
            appointment=self.completed_appt,
            repair_job=None,
            rating=5,
            comment="Existing appointment-only review",
        )
        dup_job = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {"repair_job": repair_job.id, "rating": 1},
            format="json",
        )
        self.assertEqual(dup_job.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("repair_job", dup_job.data)

        dup_auto = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {"rating": 1},
            format="json",
        )
        self.assertEqual(dup_auto.status_code, status.HTTP_403_FORBIDDEN)
        partial_appt_review.delete()

        # Case B: Existing review linked only to repair_job (appointment=None)
        WorkshopReview.objects.create(
            workshop=self.workshop,
            branch=self.branch,
            customer=self.customer_profile,
            appointment=None,
            repair_job=repair_job,
            rating=4,
            comment="Existing repair-job-only review",
        )
        dup_appt = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {"appointment": self.completed_appt.id, "rating": 1},
            format="json",
        )
        self.assertEqual(dup_appt.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("appointment", dup_appt.data)

        dup_auto_2 = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {"rating": 1},
            format="json",
        )
        self.assertEqual(dup_auto_2.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(WorkshopReview.objects.filter(workshop=self.workshop).count(), 1)

    def test_mismatched_appointment_and_repair_job_rejected_and_distinct_services_allowed(self):
        repair_1 = self._create_completed_repair(self.completed_appt)
        second_appt = Appointment.objects.create(
            customer=self.customer_profile,
            vehicle=self.vehicle,
            branch=self.branch,
            service=self.service,
            preferred_datetime=timezone.now() - timedelta(days=5),
            scheduled_datetime=timezone.now() - timedelta(days=5),
            status=Appointment.Status.COMPLETED,
        )
        repair_2 = self._create_completed_repair(second_appt)

        self.client.force_authenticate(user=self.customer)

        # Mismatched pair (appointment 1 + repair job 2) -> 400
        mismatch = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {
                "appointment": self.completed_appt.id,
                "repair_job": repair_2.id,
                "rating": 5,
            },
            format="json",
        )
        self.assertEqual(mismatch.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("repair_job", mismatch.data)

        # Matching pair (appointment 1 + repair job 1) -> 201
        matched = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {
                "appointment": self.completed_appt.id,
                "repair_job": repair_1.id,
                "branch": self.branch.id,
                "rating": 5,
                "comment": "First visit",
            },
            format="json",
        )
        self.assertEqual(matched.status_code, status.HTTP_201_CREATED)

        # Distinct second completed service can still be reviewed once -> 201
        second_ok = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {
                "repair_job": repair_2.id,
                "rating": 4,
                "comment": "Second visit",
            },
            format="json",
        )
        self.assertEqual(second_ok.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second_ok.data["appointment"], second_appt.id)
        self.assertEqual(second_ok.data["repair_job"], repair_2.id)

        # Trying to re-review second visit via appointment -> 400
        second_dup = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {"appointment": second_appt.id, "rating": 1},
            format="json",
        )
        self.assertEqual(second_dup.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(WorkshopReview.objects.filter(workshop=self.workshop).count(), 2)

    def test_branch_must_exact_match_service_actual_branch(self):
        repair_job = self._create_completed_repair(self.completed_appt)
        second_branch = WorkshopBranch.objects.create(
            workshop=self.workshop,
            name="Satellite Branch",
            address="Road 2",
            city="Islamabad",
            is_primary=False,
        )
        other_owner = User.objects.create_user(
            username="rev_other_owner",
            email="rev_other_owner@example.com",
            password="TestPass123!",
            role="WORKSHOP_OWNER",
        )
        other_workshop = Workshop.objects.create(
            owner=other_owner,
            name="Other Workshop",
        )
        other_branch = WorkshopBranch.objects.create(
            workshop=other_workshop,
            name="Other Branch",
            address="Road 9",
            city="Lahore",
            is_primary=True,
        )

        self.client.force_authenticate(user=self.customer)

        # Wrong branch within the same workshop (via appointment) -> 400
        bad_appt_branch = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {
                "appointment": self.completed_appt.id,
                "branch": second_branch.id,
                "rating": 5,
            },
            format="json",
        )
        self.assertEqual(bad_appt_branch.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("branch", bad_appt_branch.data)

        # Wrong branch within the same workshop (via repair_job) -> 400
        bad_job_branch = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {
                "repair_job": repair_job.id,
                "branch": second_branch.id,
                "rating": 5,
            },
            format="json",
        )
        self.assertEqual(bad_job_branch.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("branch", bad_job_branch.data)

        # Wrong branch within the same workshop (auto-match with no IDs) -> 400
        bad_auto_branch = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {"branch": second_branch.id, "rating": 5},
            format="json",
        )
        self.assertEqual(bad_auto_branch.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("branch", bad_auto_branch.data)

        # Branch belonging to a different workshop -> 400
        bad_other_ws_branch = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {
                "appointment": self.completed_appt.id,
                "branch": other_branch.id,
                "rating": 5,
            },
            format="json",
        )
        self.assertEqual(bad_other_ws_branch.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("branch", bad_other_ws_branch.data)

        # Exact matching branch -> 201
        ok = self.client.post(
            f"/api/workshops/{self.workshop.id}/reviews/",
            {
                "appointment": self.completed_appt.id,
                "branch": self.branch.id,
                "rating": 5,
                "comment": "Exact branch match",
            },
            format="json",
        )
        self.assertEqual(ok.status_code, status.HTTP_201_CREATED)
        self.assertEqual(ok.data["branch"], self.branch.id)

    def test_model_clean_enforces_duplicate_service_pair_and_branch_integrity(self):
        repair_1 = self._create_completed_repair(self.completed_appt)
        second_branch = WorkshopBranch.objects.create(
            workshop=self.workshop,
            name="Clean Test Branch",
            address="Road 3",
            city="Islamabad",
            is_primary=False,
        )
        second_appt = Appointment.objects.create(
            customer=self.customer_profile,
            vehicle=self.vehicle,
            branch=self.branch,
            service=self.service,
            preferred_datetime=timezone.now() - timedelta(days=4),
            scheduled_datetime=timezone.now() - timedelta(days=4),
            status=Appointment.Status.COMPLETED,
        )
        repair_2 = self._create_completed_repair(second_appt)

        # Mismatched appointment & repair_job fails clean()
        mismatch_review = WorkshopReview(
            workshop=self.workshop,
            branch=self.branch,
            customer=self.customer_profile,
            appointment=self.completed_appt,
            repair_job=repair_2,
            rating=5,
        )
        with self.assertRaises(DjangoValidationError) as ctx:
            mismatch_review.full_clean()
        self.assertIn("repair_job", ctx.exception.message_dict)

        # Wrong branch fails clean()
        wrong_branch_review = WorkshopReview(
            workshop=self.workshop,
            branch=second_branch,
            customer=self.customer_profile,
            appointment=self.completed_appt,
            rating=5,
        )
        with self.assertRaises(DjangoValidationError) as ctx:
            wrong_branch_review.full_clean()
        self.assertIn("branch", ctx.exception.message_dict)

        # Existing appointment-only review blocks repair_job review in clean()
        existing = WorkshopReview.objects.create(
            workshop=self.workshop,
            branch=self.branch,
            customer=self.customer_profile,
            appointment=self.completed_appt,
            repair_job=None,
            rating=5,
        )
        dup_via_job = WorkshopReview(
            workshop=self.workshop,
            branch=self.branch,
            customer=self.customer_profile,
            appointment=None,
            repair_job=repair_1,
            rating=4,
        )
        with self.assertRaises(DjangoValidationError):
            dup_via_job.full_clean()
        existing.delete()

        # Existing repair_job-only review blocks appointment review in clean()
        WorkshopReview.objects.create(
            workshop=self.workshop,
            branch=self.branch,
            customer=self.customer_profile,
            appointment=None,
            repair_job=repair_1,
            rating=5,
        )
        dup_via_appt = WorkshopReview(
            workshop=self.workshop,
            branch=self.branch,
            customer=self.customer_profile,
            appointment=self.completed_appt,
            repair_job=None,
            rating=4,
        )
        with self.assertRaises(DjangoValidationError):
            dup_via_appt.full_clean()
