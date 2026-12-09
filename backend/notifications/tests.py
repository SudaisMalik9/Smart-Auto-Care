

from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from .models import Notification


class NotificationAPITests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="notification_user",
            email="notification_user@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )

        self.other_user = User.objects.create_user(
            username="other_notification_user",
            email="other_notification_user@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )

        self.notification = Notification.objects.create(
            recipient=self.user,
            notification_type=Notification.NotificationType.APPOINTMENT,
            title="Appointment confirmed",
            message="Your appointment has been confirmed.",
            related_url="/appointments/1/",
        )

        self.other_notification = Notification.objects.create(
            recipient=self.other_user,
            notification_type=Notification.NotificationType.SYSTEM,
            title="Private notification",
            message="This belongs to another user.",
        )

        self.client.force_authenticate(user=self.user)

    def test_user_can_list_own_notifications(self):
        response = self.client.get("/api/notifications/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(
            response.data[0]["id"],
            self.notification.id,
        )

    def test_user_cannot_view_another_users_notification(self):
        response = self.client.get(
            f"/api/notifications/{self.other_notification.id}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_user_can_view_own_notification(self):
        response = self.client.get(
            f"/api/notifications/{self.notification.id}/"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["title"],
            "Appointment confirmed",
        )

    def test_user_can_mark_notification_as_read(self):
        response = self.client.patch(
            f"/api/notifications/{self.notification.id}/read/"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.notification.refresh_from_db()

        self.assertTrue(self.notification.is_read)
        self.assertIsNotNone(self.notification.read_at)

    def test_user_cannot_mark_another_users_notification_as_read(self):
        response = self.client.patch(
            f"/api/notifications/{self.other_notification.id}/read/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.other_notification.refresh_from_db()
        self.assertFalse(self.other_notification.is_read)

    def test_unread_count_only_includes_own_notifications(self):
        response = self.client.get(
            "/api/notifications/unread-count/"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["unread_count"], 1)

    def test_user_can_mark_all_notifications_as_read(self):
        Notification.objects.create(
            recipient=self.user,
            title="Second notification",
            message="Another notification.",
        )

        response = self.client.patch(
            "/api/notifications/read-all/"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["updated_count"], 2)

        self.assertFalse(
            Notification.objects.filter(
                recipient=self.user,
                is_read=False,
            ).exists()
        )

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.other_user,
                is_read=False,
            ).exists()
        )

    def test_user_can_delete_own_notification(self):
        response = self.client.delete(
            f"/api/notifications/{self.notification.id}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.assertFalse(
            Notification.objects.filter(
                pk=self.notification.id
            ).exists()
        )

    def test_user_cannot_delete_another_users_notification(self):
        response = self.client.delete(
            f"/api/notifications/{self.other_notification.id}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.assertTrue(
            Notification.objects.filter(
                pk=self.other_notification.id
            ).exists()
        )

    def test_notification_endpoints_require_authentication(self):
        self.client.force_authenticate(user=None)

        response = self.client.get("/api/notifications/")

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )