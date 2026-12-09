
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from .models import Notification, DeviceToken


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

    # --------------------------------------------------
    # NOTIFICATION API TESTS
    # --------------------------------------------------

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

    # --------------------------------------------------
    # DEVICE TOKEN API TESTS
    # --------------------------------------------------

    def test_user_can_register_android_device_token(self):
        response = self.client.post(
            "/api/notifications/devices/",
            {
                "token": "android_token_customer_001",
                "platform": "ANDROID",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertTrue(
            DeviceToken.objects.filter(
                user=self.user,
                token="android_token_customer_001",
                platform="ANDROID",
                is_active=True,
            ).exists()
        )

    def test_user_can_register_ios_device_token(self):
        response = self.client.post(
            "/api/notifications/devices/",
            {
                "token": "ios_token_customer_001",
                "platform": "IOS",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

    def test_registering_existing_token_reactivates_it(self):
        DeviceToken.objects.create(
            user=self.user,
            token="existing_inactive_token",
            platform="ANDROID",
            is_active=False,
        )

        response = self.client.post(
            "/api/notifications/devices/",
            {
                "token": "existing_inactive_token",
                "platform": "ANDROID",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        device = DeviceToken.objects.get(
            token="existing_inactive_token"
        )

        self.assertTrue(device.is_active)

    def test_user_cannot_claim_another_users_device_token(self):
        DeviceToken.objects.create(
            user=self.other_user,
            token="another_users_device_token",
            platform="ANDROID",
        )

        response = self.client.post(
            "/api/notifications/devices/",
            {
                "token": "another_users_device_token",
                "platform": "ANDROID",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_409_CONFLICT,
        )

        device = DeviceToken.objects.get(
            token="another_users_device_token"
        )

        self.assertEqual(device.user, self.other_user)

    def test_user_can_deactivate_own_device_token(self):
        DeviceToken.objects.create(
            user=self.user,
            token="my_device_token_to_deactivate",
            platform="ANDROID",
        )

        response = self.client.delete(
            "/api/notifications/devices/",
            {
                "token": "my_device_token_to_deactivate",
                "platform": "ANDROID",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        device = DeviceToken.objects.get(
            token="my_device_token_to_deactivate"
        )

        self.assertFalse(device.is_active)

    def test_user_cannot_deactivate_another_users_device_token(self):
        DeviceToken.objects.create(
            user=self.other_user,
            token="other_users_protected_token",
            platform="ANDROID",
        )

        response = self.client.delete(
            "/api/notifications/devices/",
            {
                "token": "other_users_protected_token",
                "platform": "ANDROID",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

        device = DeviceToken.objects.get(
            token="other_users_protected_token"
        )

        self.assertTrue(device.is_active)

    def test_device_token_registration_requires_authentication(self):
        self.client.force_authenticate(user=None)

        response = self.client.post(
            "/api/notifications/devices/",
            {
                "token": "unauthenticated_device_token",
                "platform": "ANDROID",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        self.assertFalse(
            DeviceToken.objects.filter(
                token="unauthenticated_device_token"
            ).exists()
        )

    def test_invalid_device_platform_is_rejected(self):
        response = self.client.post(
            "/api/notifications/devices/",
            {
                "token": "invalid_platform_token",
                "platform": "WINDOWS",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_empty_device_token_is_rejected(self):
        response = self.client.post(
            "/api/notifications/devices/",
            {
                "token": "",
                "platform": "ANDROID",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

from django.test import TestCase

from notifications.services import create_notification


class NotificationServiceTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="service_notification_user",
            email="service_notification_user@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )

    def test_create_notification_with_all_fields(self):
        notification = create_notification(
            recipient=self.user,
            notification_type=Notification.NotificationType.APPOINTMENT,
            title="Appointment confirmed",
            message="Your appointment has been confirmed.",
            related_url="/appointments/1/",
        )

        self.assertEqual(notification.recipient, self.user)
        self.assertEqual(
            notification.notification_type,
            Notification.NotificationType.APPOINTMENT,
        )
        self.assertEqual(notification.title, "Appointment confirmed")
        self.assertEqual(
            notification.message,
            "Your appointment has been confirmed.",
        )
        self.assertEqual(notification.related_url, "/appointments/1/")
        self.assertFalse(notification.is_read)

    def test_create_notification_uses_system_type_by_default(self):
        notification = create_notification(
            recipient=self.user,
            title="System update",
            message="A system update is available.",
        )

        self.assertEqual(
            notification.notification_type,
            Notification.NotificationType.SYSTEM,
        )
        self.assertEqual(notification.related_url, "")

    def test_create_notification_strips_whitespace(self):
        notification = create_notification(
            recipient=self.user,
            title="  Appointment update  ",
            message="  Your appointment changed.  ",
            related_url="  /appointments/2/  ",
        )

        self.assertEqual(notification.title, "Appointment update")
        self.assertEqual(
            notification.message,
            "Your appointment changed.",
        )
        self.assertEqual(notification.related_url, "/appointments/2/")

    def test_create_notification_rejects_missing_recipient(self):
        with self.assertRaises(ValueError):
            create_notification(
                recipient=None,
                title="Test",
                message="Test message",
            )

    def test_create_notification_rejects_empty_title(self):
        with self.assertRaises(ValueError):
            create_notification(
                recipient=self.user,
                title="   ",
                message="Test message",
            )

    def test_create_notification_rejects_empty_message(self):
        with self.assertRaises(ValueError):
            create_notification(
                recipient=self.user,
                title="Test",
                message="   ",
            )
