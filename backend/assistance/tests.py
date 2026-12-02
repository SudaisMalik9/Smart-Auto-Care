
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from assistance.models import AssistanceCategory, AssistanceRequest
from customers.models import CustomerProfile, CustomerVehicle
from staff.models import BranchStaff, MechanicProfile
from workshops.models import Workshop, WorkshopBranch


User = get_user_model()
Role = User.Role


class AssistanceAPITests(APITestCase):

    def setUp(self):
        self.customer_user = User.objects.create_user(
            username="help_customer",
            email="help_customer@test.com",
            password="TestPass123!",
            role=Role.CUSTOMER,
        )

        self.customer = CustomerProfile.objects.create(
            user=self.customer_user
        )

        self.vehicle = CustomerVehicle.objects.create(
            customer=self.customer,
            make="Toyota",
            model="Corolla",
            year=2022,
        )

        self.category, created = AssistanceCategory.objects.get_or_create(
            name="Engine Problem",
            defaults={"description": "Engine issues"},
        )

        self.owner = User.objects.create_user(
            username="help_owner",
            email="help_owner@test.com",
            password="TestPass123!",
            role=Role.WORKSHOP_OWNER,
        )

        self.workshop = Workshop.objects.create(
            owner=self.owner,
            name="Test Workshop",
        )

        self.branch = WorkshopBranch.objects.create(
            workshop=self.workshop,
            name="Main Branch",
            address="Test Address",
            city="Rawalpindi",
        )

        self.mechanic_user = User.objects.create_user(
            username="help_mechanic",
            email="help_mechanic@test.com",
            password="TestPass123!",
            role=Role.MECHANIC,
        )

        self.mechanic = MechanicProfile.objects.create(
            user=self.mechanic_user,
            is_available=True,
        )

        self.membership = BranchStaff.objects.create(
            branch=self.branch,
            user=self.mechanic_user,
            position=BranchStaff.Position.MECHANIC,
            is_active=True,
        )

    def create_request(self):
        return AssistanceRequest.objects.create(
            customer=self.customer,
            vehicle=self.vehicle,
            category=self.category,
            description="Engine is making unusual noise.",
        )

    def test_customer_can_list_categories(self):
        self.client.force_authenticate(self.customer_user)

        response = self.client.get("/api/assistance/categories/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(response.data), 1)

    def test_customer_can_create_help_request(self):
        self.client.force_authenticate(self.customer_user)

        response = self.client.post(
            "/api/assistance/requests/",
            {
                "vehicle": self.vehicle.id,
                "category": self.category.id,
                "description": "Engine is making unusual noise.",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(AssistanceRequest.objects.count(), 1)

    def test_customer_cannot_use_another_customers_vehicle(self):
        other_user = User.objects.create_user(
            username="other_customer",
            email="other_customer@test.com",
            password="TestPass123!",
            role=Role.CUSTOMER,
        )

        other_profile = CustomerProfile.objects.create(
            user=other_user
        )

        other_vehicle = CustomerVehicle.objects.create(
            customer=other_profile,
            make="Honda",
            model="Civic",
            year=2021,
        )

        self.client.force_authenticate(self.customer_user)

        response = self.client.post(
            "/api/assistance/requests/",
            {
                "vehicle": other_vehicle.id,
                "category": self.category.id,
                "description": "Need help.",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_customer_can_request_mechanic(self):
        assistance_request = self.create_request()

        self.client.force_authenticate(self.customer_user)

        response = self.client.post(
            f"/api/assistance/requests/{assistance_request.id}/request-mechanic/",
            {"branch": self.branch.id},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        assistance_request.refresh_from_db()

        self.assertEqual(
            assistance_request.status,
            AssistanceRequest.Status.REQUESTED,
        )
        self.assertEqual(assistance_request.branch, self.branch)

    def test_mechanic_can_see_available_mechanics(self):
        self.client.force_authenticate(self.customer_user)

        response = self.client.get(
            f"/api/assistance/mechanics/available/?branch={self.branch.id}"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_assigned_branch_mechanic_can_accept_request(self):
        assistance_request = self.create_request()
        assistance_request.branch = self.branch
        assistance_request.status = AssistanceRequest.Status.REQUESTED
        assistance_request.save()

        self.client.force_authenticate(self.mechanic_user)

        response = self.client.post(
            f"/api/assistance/requests/{assistance_request.id}/accept/"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        assistance_request.refresh_from_db()

        self.assertEqual(
            assistance_request.status,
            AssistanceRequest.Status.ACCEPTED,
        )
        self.assertEqual(assistance_request.mechanic, self.mechanic)

    def test_unassigned_mechanic_cannot_accept_request(self):
        assistance_request = self.create_request()
        assistance_request.branch = self.branch
        assistance_request.status = AssistanceRequest.Status.REQUESTED
        assistance_request.save()

        other_user = User.objects.create_user(
            username="unassigned_mechanic",
            email="unassigned@test.com",
            password="TestPass123!",
            role=Role.MECHANIC,
        )

        MechanicProfile.objects.create(user=other_user)

        self.client.force_authenticate(other_user)

        response = self.client.post(
            f"/api/assistance/requests/{assistance_request.id}/accept/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_assigned_mechanic_can_resolve_request(self):
        assistance_request = self.create_request()
        assistance_request.branch = self.branch
        assistance_request.mechanic = self.mechanic
        assistance_request.status = AssistanceRequest.Status.ACCEPTED
        assistance_request.save()

        self.client.force_authenticate(self.mechanic_user)

        response = self.client.post(
            f"/api/assistance/requests/{assistance_request.id}/resolve/"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        assistance_request.refresh_from_db()

        self.assertEqual(
            assistance_request.status,
            AssistanceRequest.Status.RESOLVED,
        )
        self.assertIsNotNone(assistance_request.resolved_at)

    def test_customer_cannot_view_another_customers_request(self):
        assistance_request = self.create_request()

        other_user = User.objects.create_user(
            username="second_customer",
            email="second_customer@test.com",
            password="TestPass123!",
            role=Role.CUSTOMER,
        )

        CustomerProfile.objects.create(user=other_user)

        self.client.force_authenticate(other_user)

        response = self.client.get(
            f"/api/assistance/requests/{assistance_request.id}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )
