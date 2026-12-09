
from datetime import time, timedelta

from django.utils import timezone

from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from customers.models import CustomerProfile
from notifications.models import Notification
from workshops.models import Workshop, WorkshopBranch, WorkshopDepartment

from .models import (
    BranchStaff,
    MechanicInvitation,
    MechanicProfile,
    MechanicSkill,
    StaffWorkingHours,
)


class StaffAPITestCase(APITestCase):
    PASSWORD = "Xy9!pQ7#vL2@zR4"

    def setUp(self):
        self.owner = User.objects.create_user(
            username="workshopowner",
            email="owner@example.com",
            password=self.PASSWORD,
            role=User.Role.WORKSHOP_OWNER,
        )

        self.other_owner = User.objects.create_user(
            username="otherowner",
            email="otherowner@example.com",
            password=self.PASSWORD,
            role=User.Role.WORKSHOP_OWNER,
        )

        self.customer = User.objects.create_user(
            username="customer1",
            email="customer@example.com",
            password=self.PASSWORD,
            role=User.Role.CUSTOMER,
        )
        CustomerProfile.objects.create(user=self.customer)

        self.admin = User.objects.create_superuser(
            username="admin1",
            email="admin@example.com",
            password=self.PASSWORD,
        )

        self.mechanic = User.objects.create_user(
            username="mechanic1",
            email="mechanic@example.com",
            password=self.PASSWORD,
            role=User.Role.MECHANIC,
        )
        MechanicProfile.objects.create(user=self.mechanic)

        self.workshop = Workshop.objects.create(
            owner=self.owner,
            name="Malik Auto Workshop",
            email="workshop@example.com",
            phone="03001234567",
        )

        self.branch = WorkshopBranch.objects.create(
            workshop=self.workshop,
            name="Main Branch",
            address="Main Road",
            city="Rawalpindi",
            is_primary=True,
        )

        self.other_workshop = Workshop.objects.create(
            owner=self.other_owner,
            name="Other Auto Workshop",
            email="otherworkshop@example.com",
        )

        self.other_branch = WorkshopBranch.objects.create(
            workshop=self.other_workshop,
            name="Other Branch",
            address="Other Road",
            city="Islamabad",
            is_primary=True,
        )

        self.department = WorkshopDepartment.objects.create(
            branch=self.branch,
            name="Engine Department",
        )

        self.other_department = WorkshopDepartment.objects.create(
            branch=self.other_branch,
            name="Electrical Department",
        )

        self.staff_member = BranchStaff.objects.create(
            branch=self.branch,
            user=self.mechanic,
            position=BranchStaff.Position.MECHANIC,
        )

    def authenticate(self, user):
        self.client.force_authenticate(user=user)

    def create_invitation(self, email="newmechanic@example.com", branch=None):
        return MechanicInvitation.objects.create(
            branch=branch or self.branch,
            email=email,
            invited_by=self.owner,
        )

    def invite_mechanic(self, email="newmechanic@example.com"):
        self.authenticate(self.owner)

        return self.client.post(
            "/api/staff/invitations/",
            {
                "branch_id": self.branch.id,
                "email": email,
            },
            format="json",
        )

    # ---------------------------------------------------------
    # Staff listing and branch access
    # ---------------------------------------------------------

    def test_workshop_owner_can_list_own_branch_staff(self):
        self.authenticate(self.owner)

        response = self.client.get("/api/staff/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id"], self.staff_member.id)

    def test_workshop_owner_can_filter_staff_by_branch(self):
        self.authenticate(self.owner)

        response = self.client.get(
            f"/api/staff/?branch={self.branch.id}"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_workshop_owner_cannot_view_another_workshops_staff(self):
        other_staff = BranchStaff.objects.create(
            branch=self.other_branch,
            user=User.objects.create_user(
                username="othermechanic",
                email="othermechanic@example.com",
                password=self.PASSWORD,
                role=User.Role.MECHANIC,
            ),
            position=BranchStaff.Position.MECHANIC,
        )

        self.authenticate(self.owner)

        response = self.client.get(
            f"/api/staff/{other_staff.id}/"
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_customer_cannot_list_staff(self):
        self.authenticate(self.customer)

        response = self.client.get("/api/staff/")

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_mechanic_can_view_own_staff_membership(self):
        self.authenticate(self.mechanic)

        response = self.client.get(
            f"/api/staff/{self.staff_member.id}/"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["user"], self.mechanic.id)

    def test_mechanic_cannot_update_staff_membership(self):
        self.authenticate(self.mechanic)

        response = self.client.patch(
            f"/api/staff/{self.staff_member.id}/",
            {"position": BranchStaff.Position.RECEPTIONIST},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_owner_can_update_staff_position(self):
        self.authenticate(self.owner)

        response = self.client.patch(
            f"/api/staff/{self.staff_member.id}/",
            {"position": BranchStaff.Position.SERVICE_ADVISOR},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.staff_member.refresh_from_db()
        self.assertEqual(
            self.staff_member.position,
            BranchStaff.Position.SERVICE_ADVISOR,
        )

    def test_owner_cannot_assign_department_from_another_branch(self):
        self.authenticate(self.owner)

        response = self.client.patch(
            f"/api/staff/{self.staff_member.id}/",
            {"departments": [self.other_department.id]},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_owner_can_deactivate_staff_membership(self):
        self.authenticate(self.owner)

        response = self.client.post(
            f"/api/staff/{self.staff_member.id}/deactivate/"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.staff_member.refresh_from_db()
        self.assertFalse(self.staff_member.is_active)

    def test_owner_cannot_deactivate_another_workshops_staff(self):
        other_staff = BranchStaff.objects.create(
            branch=self.other_branch,
            user=User.objects.create_user(
                username="othermechanic2",
                email="othermechanic2@example.com",
                password=self.PASSWORD,
                role=User.Role.MECHANIC,
            ),
            position=BranchStaff.Position.MECHANIC,
        )

        self.authenticate(self.owner)

        response = self.client.post(
            f"/api/staff/{other_staff.id}/deactivate/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    # ---------------------------------------------------------
    # Mechanic invitations
    # ---------------------------------------------------------

    def test_workshop_owner_can_create_mechanic_invitation(self):
        response = self.invite_mechanic()

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(
            response.data["invitation"]["email"],
            "newmechanic@example.com",
        )
        self.assertIn("acceptance_token", response.data)

        invitation = MechanicInvitation.objects.get(
            email="newmechanic@example.com"
        )
        self.assertEqual(
            invitation.status,
            MechanicInvitation.Status.PENDING,
        )

    def test_invitation_notifies_existing_unassigned_mechanic(self):
        unassigned_mechanic = User.objects.create_user(
            username="invitedmechanic",
            email="invitedmechanic@example.com",
            password=self.PASSWORD,
            role=User.Role.MECHANIC,
        )
        MechanicProfile.objects.create(user=unassigned_mechanic)

        response = self.invite_mechanic(
            email=unassigned_mechanic.email
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertTrue(
            Notification.objects.filter(
                recipient=unassigned_mechanic,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="Mechanic invitation received",
            ).exists()
        )

    def test_owner_cannot_invite_for_another_workshops_branch(self):
        self.authenticate(self.owner)

        response = self.client.post(
            "/api/staff/invitations/",
            {
                "branch_id": self.other_branch.id,
                "email": "newmechanic@example.com",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_customer_cannot_create_mechanic_invitation(self):
        self.authenticate(self.customer)

        response = self.client.post(
            "/api/staff/invitations/",
            {
                "branch_id": self.branch.id,
                "email": "newmechanic@example.com",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_duplicate_pending_invitation_is_rejected(self):
        self.create_invitation()

        response = self.invite_mechanic()

        self.assertEqual(
            response.status_code,
            status.HTTP_409_CONFLICT,
        )

    def test_existing_customer_email_cannot_be_invited(self):
        response = self.invite_mechanic(
            email=self.customer.email
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_owner_can_list_own_invitations(self):
        invitation = self.create_invitation()

        self.authenticate(self.owner)

        response = self.client.get("/api/staff/invitations/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id"], invitation.id)

    def test_owner_cannot_list_another_workshops_invitations(self):
        self.create_invitation(
            email="otherinvite@example.com",
            branch=self.other_branch,
        )

        self.authenticate(self.owner)

        response = self.client.get("/api/staff/invitations/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 0)

    def test_invalid_invitation_status_filter_is_rejected(self):
        self.authenticate(self.owner)

        response = self.client.get(
            "/api/staff/invitations/?status=INVALID"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_expired_invitation_is_marked_expired_when_listed(self):
        invitation = self.create_invitation()
        invitation.expires_at = timezone.now() - timedelta(minutes=1)
        invitation.save(update_fields=["expires_at"])

        self.authenticate(self.owner)

        response = self.client.get("/api/staff/invitations/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        invitation.refresh_from_db()
        self.assertEqual(
            invitation.status,
            MechanicInvitation.Status.EXPIRED,
        )

    def test_owner_can_revoke_pending_invitation(self):
        invitation = self.create_invitation()

        self.authenticate(self.owner)

        response = self.client.post(
            f"/api/staff/invitations/{invitation.id}/revoke/"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        invitation.refresh_from_db()
        self.assertEqual(
            invitation.status,
            MechanicInvitation.Status.REVOKED,
        )

    def test_revoking_invitation_notifies_existing_mechanic(self):
        unassigned_mechanic = User.objects.create_user(
            username="revokedmechanic",
            email="revokedmechanic@example.com",
            password=self.PASSWORD,
            role=User.Role.MECHANIC,
        )
        MechanicProfile.objects.create(user=unassigned_mechanic)

        invitation = self.create_invitation(
            email=unassigned_mechanic.email
        )

        self.authenticate(self.owner)

        response = self.client.post(
            f"/api/staff/invitations/{invitation.id}/revoke/"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        invitation.refresh_from_db()
        self.assertEqual(
            invitation.status,
            MechanicInvitation.Status.REVOKED,
        )

        self.assertTrue(
            Notification.objects.filter(
                recipient=unassigned_mechanic,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="Mechanic invitation revoked",
            ).exists()
        )

    def test_owner_cannot_revoke_another_workshops_invitation(self):
        invitation = self.create_invitation(
            branch=self.other_branch,
            email="private@example.com",
        )

        self.authenticate(self.owner)

        response = self.client.post(
            f"/api/staff/invitations/{invitation.id}/revoke/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    # ---------------------------------------------------------
    # Existing account invitation acceptance
    # ---------------------------------------------------------

    def test_customer_can_accept_matching_mechanic_invitation(self):
        invitation = self.create_invitation(
            email=self.customer.email
        )

        self.authenticate(self.customer)

        response = self.client.post(
            "/api/staff/invitations/accept/",
            {"token": str(invitation.token)},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.customer.refresh_from_db()
        invitation.refresh_from_db()

        self.assertEqual(
            self.customer.role,
            User.Role.MECHANIC,
        )
        self.assertEqual(
            invitation.status,
            MechanicInvitation.Status.ACCEPTED,
        )
        self.assertTrue(
            MechanicProfile.objects.filter(
                user=self.customer
            ).exists()
        )
        self.assertTrue(
            BranchStaff.objects.filter(
                branch=self.branch,
                user=self.customer,
            ).exists()
        )

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.owner,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="Mechanic joined your workshop",
            ).exists()
        )

    def test_customer_cannot_accept_invitation_for_different_email(self):
        invitation = self.create_invitation(
            email="different@example.com"
        )

        self.authenticate(self.customer)

        response = self.client.post(
            "/api/staff/invitations/accept/",
            {"token": str(invitation.token)},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.customer.refresh_from_db()
        self.assertEqual(
            self.customer.role,
            User.Role.CUSTOMER,
        )

    def test_existing_mechanic_can_accept_invitation(self):
        unassigned_mechanic = User.objects.create_user(
            username="unassignedmechanic",
            email="unassignedmechanic@example.com",
            password=self.PASSWORD,
            role=User.Role.MECHANIC,
        )
        MechanicProfile.objects.create(user=unassigned_mechanic)

        invitation = self.create_invitation(
            email=unassigned_mechanic.email
        )

        self.authenticate(unassigned_mechanic)

        response = self.client.post(
            "/api/staff/invitations/accept/",
            {"token": str(invitation.token)},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        invitation.refresh_from_db()
        self.assertEqual(
            invitation.status,
            MechanicInvitation.Status.ACCEPTED,
        )
        self.assertTrue(
            BranchStaff.objects.filter(
                branch=self.branch,
                user=unassigned_mechanic,
                is_active=True,
            ).exists()
        )

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.owner,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="Mechanic joined your workshop",
            ).exists()
        )

    def test_invalid_invitation_token_is_rejected(self):
        self.authenticate(self.mechanic)

        response = self.client.post(
            "/api/staff/invitations/accept/",
            {"token": "00000000-0000-0000-0000-000000000000"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_expired_invitation_cannot_be_accepted(self):
        invitation = self.create_invitation(
            email=self.mechanic.email
        )
        invitation.expires_at = timezone.now() - timedelta(minutes=1)
        invitation.save(update_fields=["expires_at"])

        self.authenticate(self.mechanic)

        response = self.client.post(
            "/api/staff/invitations/accept/",
            {"token": str(invitation.token)},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        invitation.refresh_from_db()
        self.assertEqual(
            invitation.status,
            MechanicInvitation.Status.EXPIRED,
        )

    def test_revoked_invitation_cannot_be_accepted(self):
        invitation = self.create_invitation(
            email=self.mechanic.email
        )
        invitation.status = MechanicInvitation.Status.REVOKED
        invitation.save(update_fields=["status"])

        self.authenticate(self.mechanic)

        response = self.client.post(
            "/api/staff/invitations/accept/",
            {"token": str(invitation.token)},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    # ---------------------------------------------------------
    # New mechanic account registration
    # ---------------------------------------------------------

    def test_new_mechanic_can_register_and_accept_invitation(self):
        invitation = self.create_invitation(
            email="brandnewmechanic@example.com"
        )

        response = self.client.post(
            "/api/staff/invitations/register/",
            {
                "token": str(invitation.token),
                "username": "brandnewmechanic",
                "password": self.PASSWORD,
                "password_confirm": self.PASSWORD,
                "first_name": "New",
                "last_name": "Mechanic",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        user = User.objects.get(
            email="brandnewmechanic@example.com"
        )
        invitation.refresh_from_db()

        self.assertEqual(user.role, User.Role.MECHANIC)
        self.assertEqual(
            invitation.status,
            MechanicInvitation.Status.ACCEPTED,
        )
        self.assertTrue(
            MechanicProfile.objects.filter(user=user).exists()
        )
        self.assertTrue(
            BranchStaff.objects.filter(
                branch=self.branch,
                user=user,
            ).exists()
        )

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.owner,
                notification_type=Notification.NotificationType.WORKSHOP,
                title="New mechanic joined your workshop",
            ).exists()
        )

    def test_new_account_registration_rejects_password_mismatch(self):
        invitation = self.create_invitation(
            email="passwordtest@example.com"
        )

        response = self.client.post(
            "/api/staff/invitations/register/",
            {
                "token": str(invitation.token),
                "username": "passwordtest",
                "password": self.PASSWORD,
                "password_confirm": "DifferentPassword123!",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertFalse(
            User.objects.filter(
                email="passwordtest@example.com"
            ).exists()
        )

    def test_new_account_registration_rejects_existing_email(self):
        invitation = self.create_invitation(
            email=self.mechanic.email
        )

        response = self.client.post(
            "/api/staff/invitations/register/",
            {
                "token": str(invitation.token),
                "username": "anothermechanic",
                "password": self.PASSWORD,
                "password_confirm": self.PASSWORD,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_409_CONFLICT,
        )

    def test_new_account_registration_rejects_expired_invitation(self):
        invitation = self.create_invitation(
            email="expiredregister@example.com"
        )
        invitation.expires_at = timezone.now() - timedelta(minutes=1)
        invitation.save(update_fields=["expires_at"])

        response = self.client.post(
            "/api/staff/invitations/register/",
            {
                "token": str(invitation.token),
                "username": "expiredmechanic",
                "password": self.PASSWORD,
                "password_confirm": self.PASSWORD,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertFalse(
            User.objects.filter(
                email="expiredregister@example.com"
            ).exists()
        )

    # ---------------------------------------------------------
    # Mechanic profiles and skills
    # ---------------------------------------------------------

    def test_mechanic_can_view_own_profile(self):
        self.authenticate(self.mechanic)

        response = self.client.get(
            "/api/staff/mechanic-profile/"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["username"],
            self.mechanic.username,
        )

    def test_mechanic_can_update_own_profile(self):
        self.authenticate(self.mechanic)

        response = self.client.patch(
            "/api/staff/mechanic-profile/",
            {
                "experience_years": 5,
                "bio": "Experienced vehicle mechanic.",
                "is_available": False,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        profile = MechanicProfile.objects.get(user=self.mechanic)
        self.assertEqual(profile.experience_years, 5)
        self.assertFalse(profile.is_available)

    def test_mechanic_can_add_active_skills(self):
        skill = MechanicSkill.objects.create(
            name="Engine Repair",
            description="Engine diagnostics and repair.",
        )

        self.authenticate(self.mechanic)

        response = self.client.patch(
            "/api/staff/mechanic-profile/",
            {"skills": [skill.id]},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        profile = MechanicProfile.objects.get(user=self.mechanic)
        self.assertIn(skill, profile.skills.all())

    def test_mechanic_cannot_add_inactive_skill(self):
        skill = MechanicSkill.objects.create(
            name="Inactive Skill",
            is_active=False,
        )

        self.authenticate(self.mechanic)

        response = self.client.patch(
            "/api/staff/mechanic-profile/",
            {"skills": [skill.id]},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_customer_cannot_view_mechanic_profile(self):
        self.authenticate(self.customer)

        response = self.client.get(
            "/api/staff/mechanic-profile/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_authenticated_user_can_list_active_skills(self):
        MechanicSkill.objects.create(name="Active Skill")
        MechanicSkill.objects.create(
            name="Inactive Skill",
            is_active=False,
        )

        self.authenticate(self.customer)

        response = self.client.get("/api/staff/skills/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(
            response.data[0]["name"],
            "Active Skill",
        )

    def test_owner_can_view_mechanic_profile_in_own_branch(self):
        self.authenticate(self.owner)

        response = self.client.get(
            f"/api/staff/mechanic-profile/?mechanic={self.mechanic.id}"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["username"],
            self.mechanic.username,
        )

    # ---------------------------------------------------------
    # Staff working hours
    # ---------------------------------------------------------

    def test_owner_can_create_staff_working_hours(self):
        self.authenticate(self.owner)

        response = self.client.post(
            f"/api/staff/{self.staff_member.id}/working-hours/",
            {
                "weekday": StaffWorkingHours.Weekday.MONDAY,
                "is_day_off": False,
                "start_time": "09:00",
                "end_time": "18:00",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertTrue(
            StaffWorkingHours.objects.filter(
                staff_member=self.staff_member,
                weekday=StaffWorkingHours.Weekday.MONDAY,
            ).exists()
        )

    def test_owner_can_create_day_off_without_times(self):
        self.authenticate(self.owner)

        response = self.client.post(
            f"/api/staff/{self.staff_member.id}/working-hours/",
            {
                "weekday": StaffWorkingHours.Weekday.SUNDAY,
                "is_day_off": True,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )
        self.assertIsNone(response.data["start_time"])
        self.assertIsNone(response.data["end_time"])

    def test_working_hours_reject_end_time_before_start_time(self):
        self.authenticate(self.owner)

        response = self.client.post(
            f"/api/staff/{self.staff_member.id}/working-hours/",
            {
                "weekday": StaffWorkingHours.Weekday.MONDAY,
                "is_day_off": False,
                "start_time": "18:00",
                "end_time": "09:00",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_duplicate_working_hours_for_same_day_are_rejected(self):
        StaffWorkingHours.objects.create(
            staff_member=self.staff_member,
            weekday=StaffWorkingHours.Weekday.MONDAY,
            start_time=time(9, 0),
            end_time=time(18, 0),
        )

        self.authenticate(self.owner)

        response = self.client.post(
            f"/api/staff/{self.staff_member.id}/working-hours/",
            {
                "weekday": StaffWorkingHours.Weekday.MONDAY,
                "is_day_off": False,
                "start_time": "10:00",
                "end_time": "19:00",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_409_CONFLICT,
        )

    def test_mechanic_can_view_own_working_hours(self):
        StaffWorkingHours.objects.create(
            staff_member=self.staff_member,
            weekday=StaffWorkingHours.Weekday.MONDAY,
            start_time=time(9, 0),
            end_time=time(18, 0),
        )

        self.authenticate(self.mechanic)

        response = self.client.get(
            f"/api/staff/{self.staff_member.id}/working-hours/"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_owner_can_update_working_hours_to_day_off(self):
        hours = StaffWorkingHours.objects.create(
            staff_member=self.staff_member,
            weekday=StaffWorkingHours.Weekday.MONDAY,
            start_time=time(9, 0),
            end_time=time(18, 0),
        )

        self.authenticate(self.owner)

        response = self.client.patch(
            (
                f"/api/staff/{self.staff_member.id}/"
                f"working-hours/{hours.id}/"
            ),
            {"is_day_off": True},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        hours.refresh_from_db()
        self.assertTrue(hours.is_day_off)
        self.assertIsNone(hours.start_time)
        self.assertIsNone(hours.end_time)

    def test_owner_can_delete_working_hours(self):
        hours = StaffWorkingHours.objects.create(
            staff_member=self.staff_member,
            weekday=StaffWorkingHours.Weekday.MONDAY,
            start_time=time(9, 0),
            end_time=time(18, 0),
        )

        self.authenticate(self.owner)

        response = self.client.delete(
            (
                f"/api/staff/{self.staff_member.id}/"
                f"working-hours/{hours.id}/"
            )
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )
        self.assertFalse(
            StaffWorkingHours.objects.filter(id=hours.id).exists()
        )

    def test_owner_cannot_manage_another_workshops_working_hours(self):
        other_user = User.objects.create_user(
            username="hoursmechanic",
            email="hoursmechanic@example.com",
            password=self.PASSWORD,
            role=User.Role.MECHANIC,
        )

        other_staff = BranchStaff.objects.create(
            branch=self.other_branch,
            user=other_user,
            position=BranchStaff.Position.MECHANIC,
        )

        self.authenticate(self.owner)

        response = self.client.post(
            f"/api/staff/{other_staff.id}/working-hours/",
            {
                "weekday": StaffWorkingHours.Weekday.MONDAY,
                "is_day_off": False,
                "start_time": "09:00",
                "end_time": "18:00",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )
