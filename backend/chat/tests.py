
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from customers.models import CustomerProfile
from notifications.models import Notification
from staff.models import BranchStaff
from workshops.models import Workshop, WorkshopBranch

from .models import Conversation, Message


class ChatAPITests(APITestCase):

    def setUp(self):
        self.customer = User.objects.create_user(
            username="chat_customer",
            email="chatcustomer@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )

        self.other_customer = User.objects.create_user(
            username="other_chat_customer",
            email="otherchat@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )

        self.owner = User.objects.create_user(
            username="chat_owner",
            email="chatowner@example.com",
            password="TestPass123!",
            role="WORKSHOP_OWNER",
        )

        self.other_owner = User.objects.create_user(
            username="other_chat_owner",
            email="otherchatowner@example.com",
            password="TestPass123!",
            role="WORKSHOP_OWNER",
        )

        self.admin = User.objects.create_user(
            username="chat_admin",
            email="chatadmin@example.com",
            password="TestPass123!",
            role="ADMIN",
        )

        self.mechanic = User.objects.create_user(
            username="chat_mechanic",
            email="chatmechanic@example.com",
            password="TestPass123!",
            role="MECHANIC",
        )

        self.profile = CustomerProfile.objects.create(
            user=self.customer,
        )

        self.other_profile = CustomerProfile.objects.create(
            user=self.other_customer,
        )

        self.workshop = Workshop.objects.create(
            owner=self.owner,
            name="Chat Workshop",
        )

        self.branch = WorkshopBranch.objects.create(
            workshop=self.workshop,
            name="Main Branch",
            address="Main Road",
            city="Rawalpindi",
        )

        self.branch_staff = BranchStaff.objects.create(
            branch=self.branch,
            user=self.mechanic,
            position=BranchStaff.Position.MECHANIC,
            is_active=True,
        )

        self.other_workshop = Workshop.objects.create(
            owner=self.other_owner,
            name="Other Chat Workshop",
        )

        self.other_branch = WorkshopBranch.objects.create(
            workshop=self.other_workshop,
            name="Other Branch",
            address="Other Road",
            city="Islamabad",
        )

        self.conversation = Conversation.objects.create(
            customer=self.profile,
            branch=self.branch,
            subject="Engine repair",
        )

    def test_empty_message_is_rejected(self):
        self.client.force_authenticate(user=self.customer)

        response = self.client.post(
            f"/api/chat/conversations/{self.conversation.id}/messages/",
            {"content": "   "},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_customer_can_create_conversation(self):
        self.client.force_authenticate(user=self.customer)

        response = self.client.post(
            "/api/chat/conversations/",
            {
                "branch": self.branch.id,
                "subject": "Brake inspection",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(
            response.data["customer"],
            self.profile.id,
        )
        self.assertEqual(
            response.data["branch"],
            self.branch.id,
        )

    def test_customer_can_list_own_conversations(self):
        self.client.force_authenticate(user=self.customer)

        response = self.client.get("/api/chat/conversations/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_customer_cannot_access_other_customer_conversation(self):
        other_conversation = Conversation.objects.create(
            customer=self.other_profile,
            branch=self.branch,
            subject="Private conversation",
        )

        self.client.force_authenticate(user=self.customer)

        response = self.client.get(
            f"/api/chat/conversations/{other_conversation.id}/messages/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_customer_can_send_and_read_messages(self):
        self.client.force_authenticate(user=self.customer)

        send_response = self.client.post(
            f"/api/chat/conversations/{self.conversation.id}/messages/",
            {"content": "My vehicle needs an engine inspection."},
            format="json",
        )

        self.assertEqual(
            send_response.status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(
            send_response.data["sender"],
            self.customer.id,
        )

        read_response = self.client.get(
            f"/api/chat/conversations/{self.conversation.id}/messages/"
        )

        self.assertEqual(read_response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(read_response.data), 1)
        self.assertEqual(
            read_response.data[0]["content"],
            "My vehicle needs an engine inspection.",
        )

    def test_workshop_owner_can_view_own_conversations(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get("/api/chat/conversations/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_other_workshop_owner_cannot_read_conversation(self):
        self.client.force_authenticate(user=self.other_owner)

        response = self.client.get(
            f"/api/chat/conversations/{self.conversation.id}/messages/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_admin_cannot_start_conversation(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            "/api/chat/conversations/",
            {
                "branch": self.branch.id,
                "subject": "Admin conversation",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_closed_conversation_rejects_new_messages(self):
        self.conversation.status = Conversation.Status.CLOSED
        self.conversation.save()

        self.client.force_authenticate(user=self.customer)

        response = self.client.post(
            f"/api/chat/conversations/{self.conversation.id}/messages/",
            {"content": "Can I still send this?"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_message_sender_and_conversation_cannot_be_overridden(self):
        self.client.force_authenticate(user=self.customer)

        response = self.client.post(
            f"/api/chat/conversations/{self.conversation.id}/messages/",
            {
                "content": "Test message",
                "sender": self.admin.id,
                "conversation": 999999,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        message = Message.objects.get(id=response.data["id"])

        self.assertEqual(message.sender, self.customer)
        self.assertEqual(message.conversation, self.conversation)

    # -------------------------------------------------
    # CHAT NOTIFICATION TESTS
    # -------------------------------------------------

    def test_customer_message_notifies_owner_and_active_branch_staff(self):
        self.client.force_authenticate(user=self.customer)

        response = self.client.post(
            f"/api/chat/conversations/{self.conversation.id}/messages/",
            {"content": "I need an update about my vehicle."},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(
            Notification.objects.filter(recipient=self.owner).count(),
            1,
        )
        self.assertEqual(
            Notification.objects.filter(recipient=self.mechanic).count(),
            1,
        )
        self.assertEqual(
            Notification.objects.filter(recipient=self.customer).count(),
            0,
        )

        notification = Notification.objects.get(
            recipient=self.owner,
        )

        self.assertEqual(
            notification.notification_type,
            Notification.NotificationType.SYSTEM,
        )
        self.assertEqual(
            notification.title,
            "New chat message",
        )
        self.assertEqual(
            notification.related_url,
            f"/chat/conversations/{self.conversation.id}/messages/",
        )

    def test_workshop_owner_message_notifies_customer_only(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            f"/api/chat/conversations/{self.conversation.id}/messages/",
            {"content": "We are checking your vehicle."},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(
            Notification.objects.filter(recipient=self.customer).count(),
            1,
        )
        self.assertEqual(
            Notification.objects.filter(recipient=self.owner).count(),
            0,
        )
        self.assertEqual(
            Notification.objects.filter(recipient=self.mechanic).count(),
            0,
        )

    def test_mechanic_message_notifies_customer_only(self):
        self.client.force_authenticate(user=self.mechanic)

        response = self.client.post(
            f"/api/chat/conversations/{self.conversation.id}/messages/",
            {"content": "Your vehicle inspection is underway."},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(
            Notification.objects.filter(recipient=self.customer).count(),
            1,
        )
        self.assertEqual(
            Notification.objects.filter(recipient=self.mechanic).count(),
            0,
        )
        self.assertEqual(
            Notification.objects.filter(recipient=self.owner).count(),
            0,
        )

    def test_customer_message_does_not_notify_inactive_branch_staff(self):
        inactive_staff = User.objects.create_user(
            username="inactive_chat_staff",
            email="inactivechatstaff@example.com",
            password="TestPass123!",
            role="MECHANIC",
        )

        BranchStaff.objects.create(
            branch=self.branch,
            user=inactive_staff,
            position=BranchStaff.Position.MECHANIC,
            is_active=False,
        )

        self.client.force_authenticate(user=self.customer)

        response = self.client.post(
            f"/api/chat/conversations/{self.conversation.id}/messages/",
            {"content": "Please check my vehicle."},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(
            Notification.objects.filter(
                recipient=inactive_staff,
            ).count(),
            0,
        )

    def test_owner_who_is_also_branch_staff_gets_one_notification(self):
        BranchStaff.objects.create(
            branch=self.branch,
            user=self.owner,
            position=BranchStaff.Position.BRANCH_ADMIN,
            is_active=True,
        )

        self.client.force_authenticate(user=self.customer)

        response = self.client.post(
            f"/api/chat/conversations/{self.conversation.id}/messages/",
            {"content": "I need help with my vehicle."},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(
            Notification.objects.filter(recipient=self.owner).count(),
            1,
        )
        self.assertEqual(
            Notification.objects.filter(recipient=self.mechanic).count(),
            1,
        )
