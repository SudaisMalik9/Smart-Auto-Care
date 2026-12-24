from datetime import timedelta
from decimal import Decimal
import tempfile

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone

from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from accounts.models import User
from appointments.models import Appointment
from assistance.models import AssistanceCategory, AssistanceRequest
from billing.models import Invoice
from chat.models import Conversation
from customers.models import CustomerProfile, CustomerVehicle
from notifications.models import Notification
from repairs.models import RepairJob
from staff.models import BranchStaff, MechanicProfile
from workshops.models import (
    BranchManagerInvitation,
    BranchRegistrationApplication,
    Workshop,
    WorkshopBranch,
    WorkshopDepartment,
    WorkshopService,
)


VALID_PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    EMAIL_NOTIFICATIONS_ENABLED=True,
    PUSH_NOTIFICATION_BACKEND="console",
)
class BranchManagerWorkflowTests(APITestCase):
    def setUp(self):
        self._temp_media = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp_media.cleanup)
        self._media_override = override_settings(MEDIA_ROOT=self._temp_media.name)
        self._media_override.enable()
        self.addCleanup(self._media_override.disable)

        self.admin = User.objects.create_user(
            username="bm_admin",
            email="bm_admin@example.com",
            password="StrongPassword!123",
            role=User.Role.ADMIN,
        )
        self.owner = User.objects.create_user(
            username="bm_owner",
            email="bm_owner@example.com",
            password="StrongPassword!123",
            first_name="Owner",
            last_name="One",
            role=User.Role.WORKSHOP_OWNER,
        )
        self.other_owner = User.objects.create_user(
            username="bm_other_owner",
            email="bm_other_owner@example.com",
            password="StrongPassword!123",
            role=User.Role.WORKSHOP_OWNER,
        )
        self.customer_user = User.objects.create_user(
            username="bm_customer",
            email="bm_customer@example.com",
            password="StrongPassword!123",
            first_name="Cust",
            last_name="User",
            role=User.Role.CUSTOMER,
        )
        self.customer_profile = CustomerProfile.objects.create(
            user=self.customer_user
        )
        self.vehicle = CustomerVehicle.objects.create(
            customer=self.customer_profile,
            make="Toyota",
            model="Corolla",
            year=2022,
            registration_number="ISB-2022",
        )

        self.workshop = Workshop.objects.create(
            owner=self.owner,
            name="Apex Auto Works",
            email="apex@example.com",
            phone="03001112222",
        )
        self.branch1 = WorkshopBranch.objects.create(
            workshop=self.workshop,
            name="Blue Area Branch",
            address="Plot 10, Blue Area",
            city="Islamabad",
            phone="03001112223",
            email="bluearea@example.com",
            is_primary=True,
        )
        self.branch2 = WorkshopBranch.objects.create(
            workshop=self.workshop,
            name="G-11 Branch",
            address="Street 5, G-11",
            city="Islamabad",
            phone="03001112224",
            email="g11@example.com",
            is_primary=False,
        )
        self.service1 = WorkshopService.objects.create(
            branch=self.branch1,
            name="Oil Change",
            price=Decimal("3500.00"),
            estimated_duration_minutes=45,
        )
        self.service2 = WorkshopService.objects.create(
            branch=self.branch2,
            name="Wheel Alignment",
            price=Decimal("2500.00"),
            estimated_duration_minutes=60,
        )

    def _auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def test_full_new_account_invitation_and_admin_approval_flow(self):
        # 1. Owner sends Branch Manager invitation
        self._auth(self.owner)
        with self.captureOnCommitCallbacks(execute=True):
            create_resp = self.client.post(
                f"/api/workshops/branches/{self.branch1.id}/manager-invitations/",
                {"email": "new.manager@example.com"},
                format="json",
            )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        inv_token = create_resp.data["acceptance_token"]
        self.assertEqual(inv_token, create_resp.data["token"])
        self.assertEqual(create_resp.data["invitation"]["status"], "PENDING")
        self.assertTrue(
            any("new.manager@example.com" in m.to for m in mail.outbox)
        )

        # 2. Public verify shows account_exists=False
        self.client.credentials()
        verify_resp = self.client.get(
            f"/api/workshops/manager-invitations/verify/?token={inv_token}"
        )
        self.assertEqual(verify_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(verify_resp.data["account_exists"])
        self.assertEqual(
            verify_resp.data["invitation"]["branch_name"], "Blue Area Branch"
        )
        self.assertEqual(
            verify_resp.data["invitation"]["workshop_name"], "Apex Auto Works"
        )

        # Invalid token returns 404
        bad_verify = self.client.get(
            "/api/workshops/manager-invitations/verify/?token=not-a-uuid"
        )
        self.assertEqual(bad_verify.status_code, status.HTTP_404_NOT_FOUND)

        # 3. Invited user registers new account -> PENDING_ADMIN_APPROVAL
        reg_resp = self.client.post(
            "/api/workshops/manager-invitations/register/",
            {
                "token": inv_token,
                "email": "new.manager@example.com",
                "username": "branch_mgr_1",
                "first_name": "Bilal",
                "last_name": "Tariq",
                "phone": "03009998877",
                "password": "StrongPassword!789",
                "password_confirm": "StrongPassword!789",
            },
            format="json",
        )
        self.assertEqual(reg_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reg_resp.data["status"], "PENDING_ADMIN_APPROVAL")
        mgr_user = User.objects.get(username="branch_mgr_1")
        self.assertEqual(mgr_user.role, User.Role.BRANCH_MANAGER)

        # Before Admin approval, profile reports unapproved and manager/branch returns 404
        self._auth(mgr_user)
        profile_before = self.client.get("/api/auth/profile/")
        self.assertEqual(profile_before.status_code, status.HTTP_200_OK)
        self.assertEqual(
            profile_before.data["approval_status"], "PENDING_ADMIN_APPROVAL"
        )
        self.assertFalse(profile_before.data["is_approved"])
        self.assertIsNone(profile_before.data["assigned_branch"])

        assigned_before = self.client.get("/api/workshops/manager/branch/")
        self.assertEqual(assigned_before.status_code, status.HTTP_404_NOT_FOUND)

        # 4. Admin sees pending request and approves it
        self._auth(self.admin)
        admin_list = self.client.get(
            "/api/workshops/admin/manager-invitations/?status=ALL"
        )
        self.assertEqual(admin_list.status_code, status.HTTP_200_OK)
        self.assertEqual(len(admin_list.data), 1)
        inv_id = admin_list.data[0]["id"]
        self.assertEqual(admin_list.data[0]["applicant_name"], "Bilal Tariq")

        approve_resp = self.client.patch(
            f"/api/workshops/admin/manager-invitations/{inv_id}/review/",
            {"status": "APPROVED", "admin_note": "Verified credentials"},
            format="json",
        )
        self.assertEqual(approve_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(approve_resp.data["status"], "APPROVED")

        self.branch1.refresh_from_db()
        self.assertEqual(self.branch1.manager_id, mgr_user.id)
        self.assertTrue(
            BranchStaff.objects.filter(
                branch=self.branch1,
                user=mgr_user,
                position=BranchStaff.Position.BRANCH_ADMIN,
                is_active=True,
            ).exists()
        )

        # Both owner and manager receive approval notifications
        self.assertTrue(
            Notification.objects.filter(
                recipient=mgr_user,
                title="Branch Manager account approved",
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.owner,
                title="Branch Manager approved",
            ).exists()
        )

        # 5. Approved Branch Manager sees assigned branch in profile and manager/branch endpoint
        self._auth(mgr_user)
        profile_after = self.client.get("/api/auth/profile/")
        self.assertEqual(profile_after.status_code, status.HTTP_200_OK)
        self.assertTrue(profile_after.data["is_approved"])
        self.assertEqual(profile_after.data["approval_status"], "APPROVED")
        self.assertEqual(profile_after.data["branch_id"], self.branch1.id)
        self.assertEqual(
            profile_after.data["assigned_branch"]["name"], "Blue Area Branch"
        )

        branch_resp = self.client.get("/api/workshops/manager/branch/")
        self.assertEqual(branch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(branch_resp.data["id"], self.branch1.id)
        self.assertEqual(branch_resp.data["workshop_name"], "Apex Auto Works")

    def test_existing_account_returns_409_on_register_and_accepts_cleanly(self):
        self._auth(self.owner)
        create_resp = self.client.post(
            f"/api/workshops/branches/{self.branch1.id}/manager-invitations/",
            {"email": self.customer_user.email},
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        inv_token = create_resp.data["token"]

        # Verify reports account_exists=True
        self.client.credentials()
        verify_resp = self.client.get(
            f"/api/workshops/manager-invitations/verify/?token={inv_token}"
        )
        self.assertTrue(verify_resp.data["account_exists"])

        # Attempting register with existing email returns 409 Conflict
        reg_conflict = self.client.post(
            "/api/workshops/manager-invitations/register/",
            {
                "token": inv_token,
                "email": self.customer_user.email,
                "username": "duplicate_user",
                "first_name": "Cust",
                "last_name": "User",
                "password": "StrongPassword!789",
                "password_confirm": "StrongPassword!789",
            },
            format="json",
        )
        self.assertEqual(reg_conflict.status_code, status.HTTP_409_CONFLICT)

        # Accepting with mismatched user fails
        wrong_user = User.objects.create_user(
            username="wrong_person",
            email="wrong@example.com",
            password="StrongPassword!123",
            role=User.Role.CUSTOMER,
        )
        self._auth(wrong_user)
        wrong_accept = self.client.post(
            "/api/workshops/manager-invitations/accept/",
            {"token": inv_token},
            format="json",
        )
        self.assertEqual(wrong_accept.status_code, status.HTTP_400_BAD_REQUEST)

        # Accepting with matching existing customer succeeds
        self._auth(self.customer_user)
        accept_resp = self.client.post(
            "/api/workshops/manager-invitations/accept/",
            {"token": inv_token},
            format="json",
        )
        self.assertEqual(accept_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(accept_resp.data["status"], "PENDING_ADMIN_APPROVAL")

        # Admin rejection requires admin_note
        inv_id = accept_resp.data["invitation"]["id"]
        self._auth(self.admin)
        reject_no_note = self.client.patch(
            f"/api/workshops/admin/manager-invitations/{inv_id}/review/",
            {"status": "REJECTED", "admin_note": ""},
            format="json",
        )
        self.assertEqual(reject_no_note.status_code, status.HTTP_400_BAD_REQUEST)

        reject_ok = self.client.patch(
            f"/api/workshops/admin/manager-invitations/{inv_id}/review/",
            {"status": "REJECTED", "admin_note": "Incomplete background check"},
            format="json",
        )
        self.assertEqual(reject_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(reject_ok.data["status"], "REJECTED")

    def test_invitation_revoke_and_expiry(self):
        self._auth(self.owner)
        r1 = self.client.post(
            f"/api/workshops/branches/{self.branch1.id}/manager-invitations/",
            {"email": "revoke.me@example.com"},
            format="json",
        )
        inv_id = r1.data["invitation"]["id"]

        revoke_resp = self.client.post(
            f"/api/workshops/manager-invitations/{inv_id}/revoke/",
            {},
            format="json",
        )
        self.assertEqual(revoke_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(revoke_resp.data["invitation"]["status"], "REVOKED")

        # Expired invitation auto-transitions on verify
        expired_inv = BranchManagerInvitation.objects.create(
            branch=self.branch1,
            email="expired@example.com",
            invited_by=self.owner,
            expires_at=timezone.now() - timedelta(hours=1),
        )
        self.client.credentials()
        verify_exp = self.client.get(
            f"/api/workshops/manager-invitations/verify/?token={expired_inv.token}"
        )
        self.assertEqual(verify_exp.status_code, status.HTTP_200_OK)
        self.assertEqual(verify_exp.data["status"], "EXPIRED")

    def test_branch_manager_cross_app_scoping_and_owner_only_guards(self):
        # Promote an existing customer account (who retains CustomerProfile) to BRANCH_MANAGER for branch1
        manager_user = User.objects.create_user(
            username="promoted_bm",
            email="promoted_bm@example.com",
            password="StrongPassword!123",
            role=User.Role.BRANCH_MANAGER,
        )
        CustomerProfile.objects.create(user=manager_user)
        self.branch1.manager = manager_user
        self.branch1.save(update_fields=["manager"])
        BranchStaff.objects.create(
            branch=self.branch1,
            user=manager_user,
            position=BranchStaff.Position.BRANCH_ADMIN,
            is_active=True,
        )

        # Create mechanics in branch1 and branch2
        mech1 = User.objects.create_user(
            username="mech_b1",
            email="mech_b1@example.com",
            password="StrongPassword!123",
            role=User.Role.MECHANIC,
        )
        MechanicProfile.objects.create(user=mech1)
        staff1 = BranchStaff.objects.create(
            branch=self.branch1,
            user=mech1,
            position=BranchStaff.Position.MECHANIC,
            is_active=True,
        )
        mech2 = User.objects.create_user(
            username="mech_b2",
            email="mech_b2@example.com",
            password="StrongPassword!123",
            role=User.Role.MECHANIC,
        )
        MechanicProfile.objects.create(user=mech2)
        staff2 = BranchStaff.objects.create(
            branch=self.branch2,
            user=mech2,
            position=BranchStaff.Position.MECHANIC,
            is_active=True,
        )

        # Create appointments, repairs, invoices, conversations, and assistance in branch1 vs branch2
        appt1 = Appointment.objects.create(
            customer=self.customer_profile,
            vehicle=self.vehicle,
            branch=self.branch1,
            service=self.service1,
            preferred_datetime=timezone.now() + timedelta(days=1),
            status=Appointment.Status.PENDING,
        )
        appt2 = Appointment.objects.create(
            customer=self.customer_profile,
            vehicle=self.vehicle,
            branch=self.branch2,
            service=self.service2,
            preferred_datetime=timezone.now() + timedelta(days=2),
            status=Appointment.Status.PENDING,
        )
        repair1 = RepairJob.objects.create(
            appointment=appt1,
            branch=self.branch1,
            customer=self.customer_profile,
            vehicle=self.vehicle,
            status=RepairJob.Status.IN_PROGRESS,
        )
        repair2 = RepairJob.objects.create(
            appointment=appt2,
            branch=self.branch2,
            customer=self.customer_profile,
            vehicle=self.vehicle,
            status=RepairJob.Status.IN_PROGRESS,
        )
        inv1 = Invoice.objects.create(
            invoice_number="INV-BM-TEST-001",
            repair_job=repair1,
            branch=self.branch1,
            customer=self.customer_profile,
            subtotal=Decimal("3500.00"),
            total_amount=Decimal("3500.00"),
            status=Invoice.Status.UNPAID,
        )
        inv2 = Invoice.objects.create(
            invoice_number="INV-BM-TEST-002",
            repair_job=repair2,
            branch=self.branch2,
            customer=self.customer_profile,
            subtotal=Decimal("2500.00"),
            total_amount=Decimal("2500.00"),
            status=Invoice.Status.UNPAID,
        )
        conv1 = Conversation.objects.create(
            customer=self.customer_profile,
            branch=self.branch1,
            subject="Branch 1 Question",
        )
        conv2 = Conversation.objects.create(
            customer=self.customer_profile,
            branch=self.branch2,
            subject="Branch 2 Question",
        )
        cat, _ = AssistanceCategory.objects.get_or_create(name="Flat Tire")
        help1 = AssistanceRequest.objects.create(
            customer=self.customer_profile,
            vehicle=self.vehicle,
            category=cat,
            branch=self.branch1,
            description="Help at branch 1",
            status=AssistanceRequest.Status.REQUESTED,
        )
        help2 = AssistanceRequest.objects.create(
            customer=self.customer_profile,
            vehicle=self.vehicle,
            category=cat,
            branch=self.branch2,
            description="Help at branch 2",
            status=AssistanceRequest.Status.REQUESTED,
        )

        self._auth(manager_user)

        # Owner-only endpoints strictly blocked (403)
        self.assertEqual(
            self.client.get("/api/workshops/").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                f"/api/workshops/{self.workshop.id}/branches/",
                {"name": "Rogue", "address": "X", "city": "Y"},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch(
                f"/api/workshops/branches/{self.branch1.id}/",
                {"name": "Renamed"},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.delete(
                f"/api/workshops/branches/{self.branch1.id}/"
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                f"/api/workshops/branches/{self.branch1.id}/manager-invitations/",
                {"email": "other@example.com"},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                "/api/workshops/branch-applications/",
                {"name": "Illegal"},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Allowed on Branch 1, blocked/isolated on Branch 2:
        # Branch detail GET
        self.assertEqual(
            self.client.get(
                f"/api/workshops/branches/{self.branch1.id}/"
            ).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.get(
                f"/api/workshops/branches/{self.branch2.id}/"
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # Operating hours, departments, services
        self.assertEqual(
            self.client.post(
                f"/api/workshops/branches/{self.branch1.id}/departments/",
                {"name": "Engine Bay"},
                format="json",
            ).status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(
            self.client.post(
                f"/api/workshops/branches/{self.branch2.id}/departments/",
                {"name": "Other Dept"},
                format="json",
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.post(
                f"/api/workshops/branches/{self.branch1.id}/services/",
                {
                    "name": "Brake Pad Swap",
                    "price": "4500.00",
                    "estimated_duration_minutes": 60,
                },
                format="json",
            ).status_code,
            status.HTTP_201_CREATED,
        )

        # Staff & mechanic invitations scoped strictly to Branch 1
        staff_list = self.client.get("/api/staff/")
        self.assertEqual(staff_list.status_code, status.HTTP_200_OK)
        staff_ids = {item["id"] for item in staff_list.data}
        self.assertIn(staff1.id, staff_ids)
        self.assertNotIn(staff2.id, staff_ids)

        mech_invite_b1 = self.client.post(
            "/api/staff/invitations/",
            {"branch_id": self.branch1.id, "email": "newmech@example.com"},
            format="json",
        )
        self.assertEqual(mech_invite_b1.status_code, status.HTTP_201_CREATED)

        mech_invite_b2 = self.client.post(
            "/api/staff/invitations/",
            {"branch_id": self.branch2.id, "email": "newmech2@example.com"},
            format="json",
        )
        self.assertEqual(mech_invite_b2.status_code, status.HTTP_400_BAD_REQUEST)

        # Appointments scoped to Branch 1
        appts = self.client.get("/api/appointments/")
        self.assertEqual(appts.status_code, status.HTTP_200_OK)
        self.assertEqual([a["id"] for a in appts.data], [appt1.id])

        # Repairs scoped to Branch 1
        repairs = self.client.get("/api/repairs/")
        self.assertEqual(repairs.status_code, status.HTTP_200_OK)
        self.assertEqual([r["id"] for r in repairs.data], [repair1.id])

        # Billing invoices scoped to Branch 1 (even with CustomerProfile!)
        invoices = self.client.get("/api/billing/invoices/")
        self.assertEqual(invoices.status_code, status.HTTP_200_OK)
        self.assertEqual([i["id"] for i in invoices.data], [inv1.id])

        # Chat conversations scoped to Branch 1
        convs = self.client.get("/api/chat/conversations/")
        self.assertEqual(convs.status_code, status.HTTP_200_OK)
        self.assertEqual([c["id"] for c in convs.data], [conv1.id])

        # Assistance requests scoped to Branch 1
        helps = self.client.get("/api/assistance/requests/")
        self.assertEqual(helps.status_code, status.HTTP_200_OK)
        self.assertEqual([h["id"] for h in helps.data], [help1.id])
        self.assertEqual(
            self.client.get(
                f"/api/assistance/requests/{help2.id}/"
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    EMAIL_NOTIFICATIONS_ENABLED=True,
    PUSH_NOTIFICATION_BACKEND="console",
)
class BranchRegistrationApplicationTests(APITestCase):
    def setUp(self):
        self._temp_media = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp_media.cleanup)
        self._media_override = override_settings(MEDIA_ROOT=self._temp_media.name)
        self._media_override.enable()
        self.addCleanup(self._media_override.disable)

        self.admin = User.objects.create_user(
            username="br_admin",
            email="br_admin@example.com",
            password="StrongPassword!123",
            role=User.Role.ADMIN,
        )
        self.owner = User.objects.create_user(
            username="br_owner",
            email="br_owner@example.com",
            password="StrongPassword!123",
            role=User.Role.WORKSHOP_OWNER,
        )
        self.workshop = Workshop.objects.create(
            owner=self.owner,
            name="Summit Motors",
            email="summit@example.com",
            phone="03005556666",
        )
        WorkshopBranch.objects.create(
            workshop=self.workshop,
            name="Main Branch",
            address="Main Road",
            city="Lahore",
            is_primary=True,
        )

    def _auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def test_branch_registration_multipart_submit_document_download_and_approve_new_manager(self):
        self._auth(self.owner)
        pdf_doc = SimpleUploadedFile(
            "branch_license.pdf",
            VALID_PDF_BYTES,
            content_type="application/pdf",
        )
        resp = self.client.post(
            f"/api/workshops/{self.workshop.id}/branch-applications/",
            {
                "name": "DHA Phase 5 Branch",
                "email": "dha5@summit.com",
                "phone": "03007778888",
                "address": "Plot 44, Sector K, DHA Phase 5",
                "city": "Lahore",
                "description": "Full diagnostic bay",
                "is_primary": False,
                "branch_document": pdf_doc,
                "manager_mode": "new",
                "manager_first_name": "Usman",
                "manager_last_name": "Ali",
                "manager_username": "dha5_manager",
                "manager_email": "usman.dha5@summit.com",
                "manager_phone": "03009991111",
                "manager_password": "StrongPassword!456",
                "manager_password_confirm": "StrongPassword!456",
            },
            format="multipart",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        app_id = resp.data["id"]
        self.assertTrue(resp.data["has_branch_document"])
        self.assertNotIn("manager_password", resp.data)
        self.assertNotIn("manager_password_hash", resp.data)

        # Password is stored hashed, never plaintext
        app_obj = BranchRegistrationApplication.objects.get(pk=app_id)
        self.assertNotEqual(app_obj.manager_password_hash, "StrongPassword!456")
        self.assertTrue(app_obj.manager_password_hash.startswith("pbkdf2_"))

        # Admin lists application and downloads document
        self._auth(self.admin)
        list_resp = self.client.get("/api/workshops/admin/branch-applications/")
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_resp.data), 1)

        doc_resp = self.client.get(
            f"/api/workshops/admin/branch-applications/{app_id}/document/"
        )
        self.assertEqual(doc_resp.status_code, status.HTTP_200_OK)
        pdf_bytes = b"".join(doc_resp.streaming_content)
        self.assertTrue(pdf_bytes.startswith(b"%PDF-"))

        # Admin approves -> branch + Branch Manager account created
        review_resp = self.client.patch(
            f"/api/workshops/admin/branch-applications/{app_id}/review/",
            {"status": "APPROVED", "admin_note": "Documents verified"},
            format="json",
        )
        self.assertEqual(review_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(review_resp.data["status"], "APPROVED")
        created_branch_id = review_resp.data["created_branch"]
        self.assertIsNotNone(created_branch_id)

        branch = WorkshopBranch.objects.get(pk=created_branch_id)
        self.assertEqual(branch.name, "DHA Phase 5 Branch")
        self.assertIsNotNone(branch.manager)
        self.assertEqual(branch.manager.username, "dha5_manager")
        self.assertEqual(branch.manager.role, User.Role.BRANCH_MANAGER)

        # Password hash cleared after approval
        app_obj.refresh_from_db()
        self.assertEqual(app_obj.manager_password_hash, "")

        # Newly created Branch Manager can log in using submitted password
        self.client.credentials()
        login_resp = self.client.post(
            "/api/auth/login/",
            {"username": "dha5_manager", "password": "StrongPassword!456"},
            format="json",
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(login_resp.data["user"]["role"], "BRANCH_MANAGER")
        self.assertTrue(login_resp.data["user"]["is_approved"])
        self.assertEqual(login_resp.data["user"]["branch_id"], branch.id)

    def test_branch_registration_reject_and_invalid_document_blocked(self):
        self._auth(self.owner)
        bad_doc = SimpleUploadedFile(
            "fake.pdf",
            b"NOT A REAL PDF FILE",
            content_type="application/pdf",
        )
        bad_resp = self.client.post(
            "/api/workshops/branch-applications/",
            {
                "name": "Fake Doc Branch",
                "email": "fake@summit.com",
                "phone": "03001234567",
                "address": "Addr",
                "city": "Lahore",
                "branch_document": bad_doc,
                "manager_mode": "none",
            },
            format="multipart",
        )
        self.assertEqual(bad_resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid submission without manager, then Admin rejects
        ok_resp = self.client.post(
            "/api/workshops/branch-applications/",
            {
                "name": "Model Town Branch",
                "email": "mt@summit.com",
                "phone": "03001234567",
                "address": "Block C, Model Town",
                "city": "Lahore",
                "manager_mode": "none",
            },
            format="json",
        )
        self.assertEqual(ok_resp.status_code, status.HTTP_201_CREATED)
        app_id = ok_resp.data["id"]

        self._auth(self.admin)
        rej_no_note = self.client.patch(
            f"/api/workshops/admin/branch-applications/{app_id}/review/",
            {"status": "REJECTED", "admin_note": ""},
            format="json",
        )
        self.assertEqual(rej_no_note.status_code, status.HTTP_400_BAD_REQUEST)

        rej_ok = self.client.patch(
            f"/api/workshops/admin/branch-applications/{app_id}/review/",
            {"status": "REJECTED", "admin_note": "Missing municipal permit"},
            format="json",
        )
        self.assertEqual(rej_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(rej_ok.data["status"], "REJECTED")
        self.assertFalse(
            WorkshopBranch.objects.filter(name="Model Town Branch").exists()
        )
