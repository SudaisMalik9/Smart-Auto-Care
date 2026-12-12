
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from rest_framework.test import APITestCase
from rest_framework import status

from accounts.models import User
from notifications.models import Notification

from .models import (
    Workshop,
    WorkshopOwnerApplication,
    WorkshopBranch,
    BranchOperatingHours,
    WorkshopDepartment,
    WorkshopService,
)


class WorkshopOwnerApplicationTests(APITestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.settings_override = override_settings(
            MEDIA_ROOT=self.temp_dir.name
        )
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.addCleanup(self.temp_dir.cleanup)

        self.customer = User.objects.create_user(
            username="applicant1",
            email="applicant1@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )

        self.other_customer = User.objects.create_user(
            username="applicant2",
            email="applicant2@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )

        self.admin = User.objects.create_user(
            username="admin1",
            email="admin1@example.com",
            password="TestPass123!",
            role="ADMIN",
        )

        self.application_data = {
            "business_name": "Smart Auto Workshop",
            "business_email": "workshop@example.com",
            "business_phone": "03001234567",
            "business_address": "Main Boulevard",
            "city": "Lahore",
            "description": "Vehicle repair and maintenance services.",
        }

    def get_document(self):
        return SimpleUploadedFile(
            "business_registration.pdf",
            b"%PDF-1.4\nTest business registration document",
            content_type="application/pdf",
        )

    def create_application(self, applicant=None):
        return WorkshopOwnerApplication.objects.create(
            applicant=applicant or self.customer,
            business_document=self.get_document(),
            **self.application_data,
        )

    def test_customer_can_submit_application(self):
        self.client.force_authenticate(user=self.customer)

        response = self.client.post(
            "/api/workshops/applications/",
            {
                **self.application_data,
                "business_document": self.get_document(),
            },
            format="multipart",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["status"], "PENDING")
        self.assertTrue(response.data["has_business_document"])

        self.customer.refresh_from_db()
        self.assertEqual(self.customer.role, "CUSTOMER")

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.admin,
                title="New workshop owner application",
                notification_type=Notification.NotificationType.WORKSHOP,
            ).exists()
        )

    def test_application_requires_business_document(self):
        self.client.force_authenticate(user=self.customer)

        response = self.client.post(
            "/api/workshops/applications/",
            self.application_data,
            format="multipart",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_customer_can_view_own_applications(self):
        self.create_application()
        self.client.force_authenticate(user=self.customer)

        response = self.client.get("/api/workshops/applications/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_customer_cannot_view_other_users_applications(self):
        self.create_application()
        self.client.force_authenticate(user=self.other_customer)

        response = self.client.get("/api/workshops/applications/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 0)

    def test_customer_cannot_submit_duplicate_pending_application(self):
        self.create_application()
        self.client.force_authenticate(user=self.customer)

        response = self.client.post(
            "/api/workshops/applications/",
            {
                **self.application_data,
                "business_document": self.get_document(),
            },
            format="multipart",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_admin_sees_pending_applications_by_default(self):
        pending = self.create_application()

        approved = self.create_application(
            applicant=self.other_customer
        )
        approved.status = "APPROVED"
        approved.save(update_fields=["status"])

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(
            "/api/workshops/admin/applications/"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id"], pending.id)

    def test_admin_can_filter_applications_by_status(self):
        self.create_application()

        approved = self.create_application(
            applicant=self.other_customer
        )
        approved.status = "APPROVED"
        approved.save(update_fields=["status"])

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(
            "/api/workshops/admin/applications/?status=APPROVED"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["status"], "APPROVED")

    def test_admin_can_approve_application(self):
        application = self.create_application()
        self.client.force_authenticate(user=self.admin)

        response = self.client.patch(
            f"/api/workshops/admin/applications/{application.id}/review/",
            {"status": "APPROVED"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        application.refresh_from_db()
        self.customer.refresh_from_db()

        self.assertEqual(application.status, "APPROVED")
        self.assertEqual(self.customer.role, "WORKSHOP_OWNER")
        self.assertEqual(application.reviewed_by, self.admin)
        self.assertIsNotNone(application.reviewed_at)

        workshop = Workshop.objects.get(owner=self.customer)
        self.assertEqual(workshop.name, self.application_data["business_name"])
        self.assertEqual(workshop.email, self.application_data["business_email"])
        self.assertEqual(workshop.phone, self.application_data["business_phone"])

        branch = WorkshopBranch.objects.get(workshop=workshop)
        self.assertEqual(branch.name, "Main Branch")
        self.assertEqual(branch.address, self.application_data["business_address"])
        self.assertEqual(branch.city, self.application_data["city"])
        self.assertTrue(branch.is_primary)

        notification = Notification.objects.get(
            recipient=self.customer,
            title="Workshop application approved",
        )
        self.assertEqual(
            notification.notification_type,
            Notification.NotificationType.WORKSHOP,
        )
        self.assertIn("has been approved", notification.message)

    def test_admin_can_reject_application_with_reason(self):
        application = self.create_application()
        self.client.force_authenticate(user=self.admin)

        response = self.client.patch(
            f"/api/workshops/admin/applications/{application.id}/review/",
            {
                "status": "REJECTED",
                "admin_note": "Please provide valid business details.",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        application.refresh_from_db()
        self.customer.refresh_from_db()

        self.assertEqual(application.status, "REJECTED")
        self.assertEqual(self.customer.role, "CUSTOMER")
        self.assertEqual(
            application.admin_note,
            "Please provide valid business details.",
        )
        self.assertFalse(
            Workshop.objects.filter(owner=self.customer).exists()
        )

        notification = Notification.objects.get(
            recipient=self.customer,
            title="Workshop application rejected",
        )
        self.assertEqual(
            notification.notification_type,
            Notification.NotificationType.WORKSHOP,
        )
        self.assertIn(
            "Please provide valid business details.",
            notification.message,
        )

    def test_rejection_requires_reason(self):
        application = self.create_application()
        self.client.force_authenticate(user=self.admin)

        response = self.client.patch(
            f"/api/workshops/admin/applications/{application.id}/review/",
            {"status": "REJECTED"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_customer_cannot_review_application(self):
        application = self.create_application()
        self.client.force_authenticate(user=self.customer)

        response = self.client.patch(
            f"/api/workshops/admin/applications/{application.id}/review/",
            {"status": "APPROVED"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_application_cannot_be_reviewed_twice(self):
        application = self.create_application()
        application.status = "REJECTED"
        application.admin_note = "Rejected."
        application.save()

        self.client.force_authenticate(user=self.admin)

        response = self.client.patch(
            f"/api/workshops/admin/applications/{application.id}/review/",
            {"status": "APPROVED"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.customer.refresh_from_db()
        self.assertEqual(self.customer.role, "CUSTOMER")

    def test_admin_can_download_application_document(self):
        application = self.create_application()
        self.client.force_authenticate(user=self.admin)

        response = self.client.get(
            f"/api/workshops/admin/applications/{application.id}/document/"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("attachment", response["Content-Disposition"])

        downloaded_content = b"".join(response.streaming_content)
        self.assertTrue(
            downloaded_content.startswith(b"%PDF-")
        )

    def test_customer_cannot_download_application_document(self):
        application = self.create_application()
        self.client.force_authenticate(user=self.customer)

        response = self.client.get(
            f"/api/workshops/admin/applications/{application.id}/document/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )


class WorkshopCRUDTests(APITestCase):

    def setUp(self):
        self.owner = User.objects.create_user(
            username="owner1",
            email="owner1@example.com",
            password="TestPass123!",
            role="WORKSHOP_OWNER",
        )

        self.other_owner = User.objects.create_user(
            username="owner2",
            email="owner2@example.com",
            password="TestPass123!",
            role="WORKSHOP_OWNER",
        )

        self.customer = User.objects.create_user(
            username="customer1",
            email="customer1@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )

        self.admin = User.objects.create_user(
            username="admin2",
            email="admin2@example.com",
            password="TestPass123!",
            role="ADMIN",
        )

        self.workshop_data = {
            "name": "Smart Auto Care",
            "description": "Vehicle repair and maintenance.",
            "email": "smartauto@example.com",
            "phone": "03001234567",
        }

        self.workshop = Workshop.objects.create(
            owner=self.owner,
            **self.workshop_data,
        )

    def test_owner_can_create_workshop(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            "/api/workshops/",
            self.workshop_data,
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            Workshop.objects.filter(owner=self.owner).count(),
            2,
        )

    def test_owner_can_view_own_workshops(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get("/api/workshops/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_owner_cannot_view_other_owner_workshops(self):
        other_workshop = Workshop.objects.create(
            owner=self.other_owner,
            name="Other Workshop",
        )

        self.client.force_authenticate(user=self.owner)

        response = self.client.get(
            f"/api/workshops/{other_workshop.id}/"
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_owner_can_update_own_workshop(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            f"/api/workshops/{self.workshop.id}/",
            {"name": "Updated Workshop"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.workshop.refresh_from_db()
        self.assertEqual(self.workshop.name, "Updated Workshop")

    def test_owner_can_soft_delete_workshop(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.delete(
            f"/api/workshops/{self.workshop.id}/"
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        self.workshop.refresh_from_db()
        self.assertFalse(self.workshop.is_active)

    def test_owner_cannot_delete_other_owner_workshop(self):
        other_workshop = Workshop.objects.create(
            owner=self.other_owner,
            name="Other Workshop",
        )

        self.client.force_authenticate(user=self.owner)

        response = self.client.delete(
            f"/api/workshops/{other_workshop.id}/"
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

        other_workshop.refresh_from_db()
        self.assertTrue(other_workshop.is_active)

    def test_customer_cannot_access_workshop_api(self):
        self.client.force_authenticate(user=self.customer)

        response = self.client.get("/api/workshops/")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_cannot_access_workshop_owner_api(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.get("/api/workshops/")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_client_cannot_assign_workshop_to_another_owner(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            "/api/workshops/",
            {
                **self.workshop_data,
                "owner": self.other_owner.id,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        created_workshop = Workshop.objects.get(
            pk=response.data["id"]
        )

        self.assertEqual(created_workshop.owner, self.owner)
        self.assertNotEqual(created_workshop.owner, self.other_owner)

    def test_owner_cannot_update_other_owner_workshop(self):
        other_workshop = Workshop.objects.create(
            owner=self.other_owner,
            name="Private Workshop",
        )

        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(
            f"/api/workshops/{other_workshop.id}/",
            {"name": "Hacked Workshop"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

        other_workshop.refresh_from_db()
        self.assertEqual(other_workshop.name, "Private Workshop")


class WorkshopManagementAPITests(APITestCase):

    def setUp(self):
        self.owner = User.objects.create_user(
            username="management_owner",
            email="management@example.com",
            password="TestPass123!",
            role="WORKSHOP_OWNER",
        )

        self.other_owner = User.objects.create_user(
            username="other_management_owner",
            email="other_management@example.com",
            password="TestPass123!",
            role="WORKSHOP_OWNER",
        )

        self.workshop = Workshop.objects.create(
            owner=self.owner,
            name="Management Workshop",
        )

        self.other_workshop = Workshop.objects.create(
            owner=self.other_owner,
            name="Other Management Workshop",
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

        self.client.force_authenticate(user=self.owner)

    def test_owner_can_create_branch(self):
        response = self.client.post(
            f"/api/workshops/{self.workshop.id}/branches/",
            {
                "name": "Second Branch",
                "address": "Model Town",
                "city": "Lahore",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        branch = WorkshopBranch.objects.get(
            workshop=self.workshop,
            name="Second Branch",
        )

        self.assertFalse(branch.is_primary)
        self.assertTrue(branch.is_active)

    def test_first_branch_is_automatically_primary(self):
        new_workshop = Workshop.objects.create(
            owner=self.owner,
            name="New Workshop",
        )

        response = self.client.post(
            f"/api/workshops/{new_workshop.id}/branches/",
            {
                "name": "First Branch",
                "address": "Canal Road",
                "city": "Lahore",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        branch = WorkshopBranch.objects.get(
            workshop=new_workshop
        )

        self.assertTrue(branch.is_primary)

    def test_owner_cannot_access_another_owners_branches(self):
        response = self.client.get(
            f"/api/workshops/{self.other_workshop.id}/branches/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_owner_can_create_operating_hours(self):
        response = self.client.post(
            f"/api/workshops/branches/{self.branch.id}/operating-hours/",
            {
                "weekday": 0,
                "is_closed": False,
                "opening_time": "09:00:00",
                "closing_time": "18:00:00",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        hours = BranchOperatingHours.objects.get(
            branch=self.branch,
            weekday=0,
        )

        self.assertFalse(hours.is_closed)

    def test_duplicate_operating_hours_are_rejected(self):
        BranchOperatingHours.objects.create(
            branch=self.branch,
            weekday=0,
            is_closed=False,
            opening_time="09:00",
            closing_time="18:00",
        )

        response = self.client.post(
            f"/api/workshops/branches/{self.branch.id}/operating-hours/",
            {
                "weekday": 0,
                "is_closed": False,
                "opening_time": "10:00:00",
                "closing_time": "19:00:00",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_closed_day_does_not_keep_opening_times(self):
        response = self.client.post(
            f"/api/workshops/branches/{self.branch.id}/operating-hours/",
            {
                "weekday": 6,
                "is_closed": True,
                "opening_time": "09:00:00",
                "closing_time": "18:00:00",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        hours = BranchOperatingHours.objects.get(
            branch=self.branch,
            weekday=6,
        )

        self.assertTrue(hours.is_closed)
        self.assertIsNone(hours.opening_time)
        self.assertIsNone(hours.closing_time)

    def test_owner_can_create_department(self):
        response = self.client.post(
            f"/api/workshops/branches/{self.branch.id}/departments/",
            {
                "name": "Mechanical",
                "description": "Engine and mechanical repairs.",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        department = WorkshopDepartment.objects.get(
            branch=self.branch,
            name="Mechanical",
        )

        self.assertTrue(department.is_active)

    def test_owner_can_create_service(self):
        department = WorkshopDepartment.objects.create(
            branch=self.branch,
            name="Mechanical",
        )

        response = self.client.post(
            f"/api/workshops/branches/{self.branch.id}/services/",
            {
                "department": department.id,
                "name": "Engine Oil Change",
                "description": "Engine oil replacement.",
                "price": "2500.00",
                "estimated_duration_minutes": 45,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        service = WorkshopService.objects.get(
            branch=self.branch,
            name="Engine Oil Change",
        )

        self.assertEqual(service.department, department)
        self.assertEqual(service.price, 2500)
        self.assertEqual(service.estimated_duration_minutes, 45)

    def test_service_cannot_use_department_from_another_branch(self):
        other_department = WorkshopDepartment.objects.create(
            branch=self.other_branch,
            name="Electrical",
        )

        response = self.client.post(
            f"/api/workshops/branches/{self.branch.id}/services/",
            {
                "department": other_department.id,
                "name": "Electrical Repair",
                "description": "Electrical system repair.",
                "price": "1500.00",
                "estimated_duration_minutes": 30,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_negative_service_price_is_rejected(self):
        response = self.client.post(
            f"/api/workshops/branches/{self.branch.id}/services/",
            {
                "name": "Invalid Service",
                "description": "Invalid price test.",
                "price": "-100.00",
                "estimated_duration_minutes": 30,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_owner_cannot_access_another_owners_services(self):
        response = self.client.get(
            f"/api/workshops/branches/{self.other_branch.id}/services/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )


class PublicWorkshopDiscoveryTests(APITestCase):

    def setUp(self):
        from datetime import time, timedelta
        from django.utils import timezone
        from appointments.models import Appointment
        from customers.models import CustomerProfile, CustomerVehicle

        self.Appointment = Appointment
        self.timezone = timezone
        self.timedelta = timedelta
        self.time = time

        self.customer = User.objects.create_user(
            username="discovery_customer",
            email="discovery_customer@example.com",
            password="StrongPassword!123",
            role="CUSTOMER",
        )
        self.customer_profile = CustomerProfile.objects.create(
            user=self.customer,
            phone="03001112222",
            city="Islamabad",
        )
        self.vehicle = CustomerVehicle.objects.create(
            customer=self.customer_profile,
            make="Honda",
            model="Civic",
            year=2022,
            registration_number="ICT-101",
        )

        self.owner_a = User.objects.create_user(
            username="disc_owner_a",
            email="disc_owner_a@example.com",
            password="StrongPassword!123",
            role="WORKSHOP_OWNER",
        )
        self.owner_b = User.objects.create_user(
            username="disc_owner_b",
            email="disc_owner_b@example.com",
            password="StrongPassword!123",
            role="WORKSHOP_OWNER",
        )

        self.workshop_a = Workshop.objects.create(
            owner=self.owner_a,
            name="Apex Auto Care",
            description="Full service center",
            email="apex@example.com",
            phone="03001110001",
        )
        self.branch_a = WorkshopBranch.objects.create(
            workshop=self.workshop_a,
            name="Blue Area Branch",
            address="Jinnah Avenue",
            city="Islamabad",
            is_primary=True,
        )
        self.dept_a = WorkshopDepartment.objects.create(
            branch=self.branch_a,
            name="Engine & Oil",
        )
        self.service_oil = WorkshopService.objects.create(
            branch=self.branch_a,
            department=self.dept_a,
            name="Oil Change",
            description="Synthetic oil change",
            price="3500.00",
            estimated_duration_minutes=60,
        )
        self.service_inactive = WorkshopService.objects.create(
            branch=self.branch_a,
            name="Archived Service",
            price="9000.00",
            estimated_duration_minutes=60,
            is_active=False,
        )

        self.workshop_b = Workshop.objects.create(
            owner=self.owner_b,
            name="Lahore Brake Hub",
            description="Brake specialists",
            email="lahore@example.com",
            phone="03002220002",
        )
        self.branch_b = WorkshopBranch.objects.create(
            workshop=self.workshop_b,
            name="Gulberg Branch",
            address="Main Boulevard",
            city="Lahore",
            is_primary=True,
        )
        WorkshopService.objects.create(
            branch=self.branch_b,
            name="Brake Pad Replacement",
            price="4500.00",
            estimated_duration_minutes=60,
        )

        # Inactive workshop should never appear in public discovery.
        self.inactive_workshop = Workshop.objects.create(
            owner=self.owner_b,
            name="Closed Forever Motors",
            is_active=False,
        )
        WorkshopBranch.objects.create(
            workshop=self.inactive_workshop,
            name="Closed Branch",
            address="Nowhere",
            city="Islamabad",
            is_primary=True,
        )

        self.client.force_authenticate(user=self.customer)

    def test_unauthenticated_user_cannot_access_public_workshops(self):
        self.client.force_authenticate(user=None)
        response = self.client.get("/api/workshops/public/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_customer_can_list_only_active_workshops_and_filter(self):
        response = self.client.get("/api/workshops/public/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        names = [item["name"] for item in response.data]
        self.assertEqual(names, ["Apex Auto Care", "Lahore Brake Hub"])
        self.assertEqual(response.data[0]["branches"][0]["service_count"], 1)
        self.assertEqual(response.data[0]["branches"][0]["min_price"], "3500.00")

        by_city = self.client.get("/api/workshops/public/?city=islamabad")
        self.assertEqual(by_city.status_code, status.HTTP_200_OK)
        self.assertEqual([item["name"] for item in by_city.data], ["Apex Auto Care"])

        by_service = self.client.get("/api/workshops/public/?service=brake")
        self.assertEqual(by_service.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["name"] for item in by_service.data],
            ["Lahore Brake Hub"],
        )

        by_search = self.client.get("/api/workshops/public/?search=Jinnah")
        self.assertEqual(by_search.status_code, status.HTTP_200_OK)
        self.assertEqual([item["name"] for item in by_search.data], ["Apex Auto Care"])

    def test_customer_can_view_public_workshop_detail_and_active_services_only(self):
        response = self.client.get(f"/api/workshops/public/{self.workshop_a.id}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["name"], "Apex Auto Care")
        branch_data = response.data["branches"][0]
        service_names = [s["name"] for s in branch_data["services"]]
        self.assertEqual(service_names, ["Oil Change"])
        self.assertEqual(branch_data["services"][0]["department_name"], "Engine & Oil")

        inactive_response = self.client.get(
            f"/api/workshops/public/{self.inactive_workshop.id}/"
        )
        self.assertEqual(inactive_response.status_code, status.HTTP_404_NOT_FOUND)

    def test_customer_can_list_public_branches_and_branch_services(self):
        branches_res = self.client.get(
            f"/api/workshops/public/branches/?workshop={self.workshop_a.id}"
        )
        self.assertEqual(branches_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(branches_res.data), 1)
        self.assertEqual(branches_res.data[0]["name"], "Blue Area Branch")

        services_res = self.client.get(
            f"/api/workshops/public/branches/{self.branch_a.id}/services/"
            f"?department={self.dept_a.id}"
        )
        self.assertEqual(services_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(services_res.data), 1)
        self.assertEqual(services_res.data[0]["name"], "Oil Change")

    def test_available_slots_respect_operating_hours_and_existing_bookings(self):
        from datetime import datetime

        tomorrow = self.timezone.localdate() + self.timedelta(days=2)
        BranchOperatingHours.objects.create(
            branch=self.branch_a,
            weekday=tomorrow.weekday(),
            is_closed=False,
            opening_time=self.time(9, 0),
            closing_time=self.time(12, 0),
        )

        tz = self.timezone.get_current_timezone()
        booked_start = self.timezone.make_aware(
            datetime.combine(tomorrow, self.time(10, 0)),
            tz,
        )
        self.Appointment.objects.create(
            customer=self.customer_profile,
            vehicle=self.vehicle,
            branch=self.branch_a,
            service=self.service_oil,
            preferred_datetime=booked_start,
            scheduled_datetime=booked_start,
            status=self.Appointment.Status.CONFIRMED,
        )

        # Cancelled booking at 09:00 must NOT block the 09:00 slot.
        cancelled_start = self.timezone.make_aware(
            datetime.combine(tomorrow, self.time(9, 0)),
            tz,
        )
        self.Appointment.objects.create(
            customer=self.customer_profile,
            vehicle=self.vehicle,
            branch=self.branch_a,
            service=self.service_oil,
            preferred_datetime=cancelled_start,
            status=self.Appointment.Status.CANCELLED,
        )

        response = self.client.get(
            f"/api/workshops/public/branches/{self.branch_a.id}/available-slots/"
            f"?date={tomorrow.isoformat()}&service={self.service_oil.id}"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data["is_closed"])
        self.assertEqual(response.data["capacity"], 1)
        start_times = [slot["start_time"] for slot in response.data["slots"]]
        self.assertEqual(start_times, ["09:00", "11:00"])

    def test_available_slots_returns_empty_when_branch_closed_and_validates_inputs(self):
        target_day = self.timezone.localdate() + self.timedelta(days=3)
        BranchOperatingHours.objects.create(
            branch=self.branch_a,
            weekday=target_day.weekday(),
            is_closed=True,
        )

        closed_res = self.client.get(
            f"/api/workshops/public/branches/{self.branch_a.id}/available-slots/"
            f"?date={target_day.isoformat()}"
        )
        self.assertEqual(closed_res.status_code, status.HTTP_200_OK)
        self.assertTrue(closed_res.data["is_closed"])
        self.assertEqual(closed_res.data["slots"], [])

        past_day = self.timezone.localdate() - self.timedelta(days=1)
        past_res = self.client.get(
            f"/api/workshops/public/branches/{self.branch_a.id}/available-slots/"
            f"?date={past_day.isoformat()}"
        )
        self.assertEqual(past_res.status_code, status.HTTP_400_BAD_REQUEST)

        missing_date = self.client.get(
            f"/api/workshops/public/branches/{self.branch_a.id}/available-slots/"
        )
        self.assertEqual(missing_date.status_code, status.HTTP_400_BAD_REQUEST)


class WorkshopModerationAndSuspensionTests(APITestCase):

    def setUp(self):
        from datetime import timedelta
        from django.utils import timezone
        from customers.models import CustomerProfile, CustomerVehicle
        from notifications.models import Notification

        self.timedelta = timedelta
        self.timezone = timezone
        self.Notification = Notification

        self.admin = User.objects.create_user(
            username="mod_admin",
            email="mod_admin@example.com",
            password="StrongPassword!123",
            role="ADMIN",
        )
        self.owner = User.objects.create_user(
            username="mod_owner",
            email="mod_owner@example.com",
            password="StrongPassword!123",
            role="WORKSHOP_OWNER",
        )
        self.customer = User.objects.create_user(
            username="mod_customer",
            email="mod_customer@example.com",
            password="StrongPassword!123",
            role="CUSTOMER",
        )
        self.customer_profile = CustomerProfile.objects.create(
            user=self.customer,
            city="Islamabad",
        )
        self.vehicle = CustomerVehicle.objects.create(
            customer=self.customer_profile,
            make="Honda",
            model="City",
            year=2022,
            registration_number="MOD-123",
        )
        self.workshop = Workshop.objects.create(
            owner=self.owner,
            name="Moderation Test Auto",
            email="mod@example.com",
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
            name="Oil Change",
            price="2500.00",
            estimated_duration_minutes=60,
        )

    def test_admin_can_suspend_indefinitely_view_history_and_reactivate(self):
        self.client.force_authenticate(user=self.admin)

        # Reject mutually exclusive timed + indefinite.
        bad_res = self.client.post(
            f"/api/workshops/admin/moderation/workshops/{self.workshop.id}/suspend/",
            {"reason": "Violation", "indefinite": True, "duration": 2, "unit": "hours"},
            format="json",
        )
        self.assertEqual(bad_res.status_code, status.HTTP_400_BAD_REQUEST)

        # Suspend indefinitely.
        suspend_res = self.client.post(
            f"/api/workshops/admin/moderation/workshops/{self.workshop.id}/suspend/",
            {"reason": "Safety audit pending", "indefinite": True},
            format="json",
        )
        self.assertEqual(suspend_res.status_code, status.HTTP_200_OK)
        self.assertTrue(suspend_res.data["workshop"]["is_suspended"])
        self.assertTrue(suspend_res.data["workshop"]["indefinite"])

        # Admin moderation list reflects suspended state.
        list_res = self.client.get("/api/workshops/admin/moderation/workshops/")
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_res.data), 1)
        self.assertTrue(list_res.data[0]["is_suspended"])
        self.assertEqual(list_res.data[0]["suspension_reason"], "Safety audit pending")

        # Owner sees suspension status.
        self.client.force_authenticate(user=self.owner)
        owner_status = self.client.get("/api/workshops/owner/suspension-status/")
        self.assertEqual(owner_status.status_code, status.HTTP_200_OK)
        self.assertTrue(owner_status.data[0]["is_suspended"])
        self.assertEqual(owner_status.data[0]["reason"], "Safety audit pending")

        # Suspended workshop hidden from public discovery and blocked from bookings.
        self.client.force_authenticate(user=self.customer)
        public_res = self.client.get("/api/workshops/public/")
        self.assertEqual(public_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(public_res.data), 0)

        booking_res = self.client.post(
            "/api/appointments/",
            {
                "branch": self.branch.id,
                "vehicle": self.vehicle.id,
                "service": self.service.id,
                "preferred_datetime": (
                    self.timezone.now() + self.timedelta(days=1)
                ).isoformat(),
            },
            format="json",
        )
        self.assertEqual(booking_res.status_code, status.HTTP_400_BAD_REQUEST)

        # Admin reactivates workshop.
        self.client.force_authenticate(user=self.admin)
        reactivate_res = self.client.post(
            f"/api/workshops/admin/moderation/workshops/{self.workshop.id}/reactivate/",
            {"reason": "Audit cleared"},
            format="json",
        )
        self.assertEqual(reactivate_res.status_code, status.HTTP_200_OK)
        self.assertFalse(reactivate_res.data["workshop"]["is_suspended"])

        # History contains both SUSPEND and REACTIVATE entries.
        history_res = self.client.get(
            f"/api/workshops/admin/moderation/workshops/{self.workshop.id}/history/"
        )
        self.assertEqual(history_res.status_code, status.HTTP_200_OK)
        actions = [entry["action"] for entry in history_res.data]
        self.assertEqual(actions, ["REACTIVATE", "SUSPEND"])

        # Owner received notifications for both suspend and reactivate.
        self.assertEqual(
            self.Notification.objects.filter(recipient=self.owner).count(),
            2,
        )

    def test_timed_suspension_auto_expires_and_restores_access(self):
        self.client.force_authenticate(user=self.admin)
        res = self.client.post(
            f"/api/workshops/admin/moderation/workshops/{self.workshop.id}/suspend/",
            {"reason": "Temporary hold", "indefinite": False, "duration": 30, "unit": "minutes"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        # Simulate suspension_until passing in the past.
        self.workshop.refresh_from_db()
        self.workshop.suspension_until = self.timezone.now() - self.timedelta(minutes=1)
        self.workshop.save(update_fields=["suspension_until"])

        self.client.force_authenticate(user=self.owner)
        owner_status = self.client.get("/api/workshops/owner/suspension-status/")
        self.assertEqual(owner_status.status_code, status.HTTP_200_OK)
        self.assertFalse(owner_status.data[0]["is_suspended"])

        # Workshop reappears in public discovery.
        self.client.force_authenticate(user=self.customer)
        public_res = self.client.get("/api/workshops/public/")
        self.assertEqual(public_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(public_res.data), 1)

    def test_non_admin_cannot_access_moderation_endpoints(self):
        self.client.force_authenticate(user=self.owner)
        self.assertEqual(
            self.client.get("/api/workshops/admin/moderation/workshops/").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                f"/api/workshops/admin/moderation/workshops/{self.workshop.id}/suspend/",
                {"reason": "Hack", "indefinite": True},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_suspended_owner_reapproval_request_and_admin_review_workflow(self):
        # Non-suspended workshop cannot request re-approval.
        self.client.force_authenticate(user=self.owner)
        not_susp_res = self.client.post(
            "/api/workshops/owner/reapproval-requests/",
            {"workshop": self.workshop.id, "message": "Please approve."},
            format="json",
        )
        self.assertEqual(not_susp_res.status_code, status.HTTP_400_BAD_REQUEST)

        # Admin suspends workshop.
        self.client.force_authenticate(user=self.admin)
        self.client.post(
            f"/api/workshops/admin/moderation/workshops/{self.workshop.id}/suspend/",
            {"reason": "Compliance check", "indefinite": True},
            format="json",
        )

        # Owner submits re-approval request -> admin notified.
        self.client.force_authenticate(user=self.owner)
        req_res = self.client.post(
            "/api/workshops/owner/reapproval-requests/",
            {
                "workshop": self.workshop.id,
                "message": "We resolved all compliance issues.",
            },
            format="json",
        )
        self.assertEqual(req_res.status_code, status.HTTP_201_CREATED)
        req_id = req_res.data["id"]
        self.assertTrue(
            self.Notification.objects.filter(
                recipient=self.admin,
                title="Workshop re-approval requested",
            ).exists()
        )

        # Duplicate pending re-approval request is rejected.
        dup_res = self.client.post(
            "/api/workshops/owner/reapproval-requests/",
            {"workshop": self.workshop.id, "message": "Duplicate request"},
            format="json",
        )
        self.assertEqual(dup_res.status_code, status.HTTP_400_BAD_REQUEST)

        # Owner suspension-status includes latest_reapproval_request.
        status_res = self.client.get("/api/workshops/owner/suspension-status/")
        self.assertEqual(
            status_res.data[0]["latest_reapproval_request"]["status"],
            "PENDING",
        )

        # Admin rejects without reason -> 400.
        self.client.force_authenticate(user=self.admin)
        bad_reject = self.client.patch(
            f"/api/workshops/admin/moderation/reapproval-requests/{req_id}/review/",
            {"status": "REJECTED", "admin_note": ""},
            format="json",
        )
        self.assertEqual(bad_reject.status_code, status.HTTP_400_BAD_REQUEST)

        # Admin rejects with reason -> workshop stays suspended.
        reject_res = self.client.patch(
            f"/api/workshops/admin/moderation/reapproval-requests/{req_id}/review/",
            {"status": "REJECTED", "admin_note": "Need updated fire certificate"},
            format="json",
        )
        self.assertEqual(reject_res.status_code, status.HTTP_200_OK)
        self.workshop.refresh_from_db()
        self.assertTrue(self.workshop.is_suspended)

        # Owner submits a fresh re-approval request after rejection.
        self.client.force_authenticate(user=self.owner)
        req2_res = self.client.post(
            "/api/workshops/owner/reapproval-requests/",
            {
                "workshop": self.workshop.id,
                "message": "Fire certificate uploaded and verified.",
            },
            format="json",
        )
        self.assertEqual(req2_res.status_code, status.HTTP_201_CREATED)
        req2_id = req2_res.data["id"]

        # Admin approves -> workshop is automatically reactivated & logged.
        self.client.force_authenticate(user=self.admin)
        list_res = self.client.get(
            "/api/workshops/admin/moderation/reapproval-requests/"
        )
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_res.data), 1)
        self.assertEqual(list_res.data[0]["id"], req2_id)

        approve_res = self.client.patch(
            f"/api/workshops/admin/moderation/reapproval-requests/{req2_id}/review/",
            {"status": "APPROVED", "admin_note": "Verified, welcome back"},
            format="json",
        )
        self.assertEqual(approve_res.status_code, status.HTTP_200_OK)
        self.workshop.refresh_from_db()
        self.assertFalse(self.workshop.is_suspended)

        history_res = self.client.get(
            f"/api/workshops/admin/moderation/workshops/{self.workshop.id}/history/"
        )
        self.assertEqual(history_res.data[0]["action"], "REACTIVATE")
