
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


class PushNotificationDeliveryTests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="push_customer",
            email="push_customer@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )
        self.other_user = User.objects.create_user(
            username="push_other",
            email="push_other@example.com",
            password="TestPass123!",
            role="CUSTOMER",
        )
        self.admin = User.objects.create_user(
            username="push_admin",
            email="push_admin@example.com",
            password="TestPass123!",
            role="ADMIN",
        )
        self.android_device = DeviceToken.objects.create(
            user=self.user,
            token="fcm_android_token_001",
            platform=DeviceToken.Platform.ANDROID,
            is_active=True,
        )
        self.web_device = DeviceToken.objects.create(
            user=self.user,
            token="fcm_web_token_001",
            platform=DeviceToken.Platform.WEB,
            is_active=True,
        )
        self.inactive_device = DeviceToken.objects.create(
            user=self.user,
            token="fcm_inactive_token_001",
            platform=DeviceToken.Platform.IOS,
            is_active=False,
        )
        self.client.force_authenticate(user=self.user)

    def test_user_can_list_own_active_devices(self):
        DeviceToken.objects.create(
            user=self.other_user,
            token="other_user_device_001",
            platform=DeviceToken.Platform.ANDROID,
            is_active=True,
        )

        response = self.client.get("/api/notifications/devices/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)
        platforms = {item["platform"] for item in response.data}
        self.assertEqual(platforms, {"ANDROID", "WEB"})

    def test_create_notification_dispatches_console_push_on_commit(self):
        from django.test import override_settings
        from .models import PushDeliveryLog

        with override_settings(PUSH_NOTIFICATION_BACKEND="console"):
            with self.captureOnCommitCallbacks(execute=True):
                notification = create_notification(
                    recipient=self.user,
                    notification_type=Notification.NotificationType.APPOINTMENT,
                    title="Booking confirmed",
                    message="Your service slot is confirmed.",
                    related_url="/appointments/42",
                )

        logs = PushDeliveryLog.objects.filter(notification=notification)
        self.assertEqual(logs.count(), 2)
        self.assertTrue(
            all(
                log.provider == "console"
                and log.status == PushDeliveryLog.Status.SENT
                for log in logs
            )
        )

    def test_rolled_back_transaction_does_not_dispatch_push(self):
        from django.db import transaction
        from django.test import override_settings
        from .models import PushDeliveryLog

        with override_settings(PUSH_NOTIFICATION_BACKEND="console"):
            try:
                with self.captureOnCommitCallbacks(execute=True):
                    with transaction.atomic():
                        create_notification(
                            recipient=self.user,
                            title="Should not send",
                            message="This transaction rolls back.",
                        )
                        raise RuntimeError("Simulated rollback")
            except RuntimeError:
                pass

        self.assertEqual(PushDeliveryLog.objects.count(), 0)

    def test_fcm_backend_falls_back_safely_to_console_without_credentials(self):
        from django.test import override_settings
        from .models import PushDeliveryLog
        from .push import ConsolePushProvider, dispatch_push_for_notification, get_push_provider

        with override_settings(
            PUSH_NOTIFICATION_BACKEND="fcm",
            FCM_PROJECT_ID="",
            FCM_SERVICE_ACCOUNT_FILE="",
            FCM_SERVICE_ACCOUNT_JSON="",
        ):
            provider = get_push_provider()
            self.assertIsInstance(provider, ConsolePushProvider)

            notification = create_notification(
                recipient=self.user,
                title="Fallback check",
                message="Should safely fall back to console.",
                send_push=False,
            )
            logs = dispatch_push_for_notification(notification.id)
            self.assertEqual(len(logs), 2)
            self.assertEqual(logs[0].provider, "console")
            self.assertEqual(logs[0].status, PushDeliveryLog.Status.SENT)

    def test_fcm_v1_provider_sends_payload_and_records_message_id(self):
        from unittest.mock import MagicMock, patch
        from .models import PushDeliveryLog
        from .push import FCMv1PushProvider, dispatch_push_for_notification

        notification = create_notification(
            recipient=self.user,
            notification_type=Notification.NotificationType.REPAIR_UPDATE,
            title="Repair ready",
            message="Your vehicle is ready for pickup.",
            related_url="/repairs/7",
            send_push=False,
        )

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.content = b'{"name": "projects/demo/messages/12345"}'
        mock_response.json.return_value = {
            "name": "projects/demo/messages/12345"
        }

        provider = FCMv1PushProvider(
            project_id="demo-project",
            service_account_json='{"project_id": "demo-project"}',
        )

        with patch.object(
            provider, "_load_credentials", return_value="fake-oauth-token"
        ), patch(
            "notifications.push.requests.post", return_value=mock_response
        ) as mock_post:
            logs = dispatch_push_for_notification(
                notification.id,
                provider=provider,
            )

        self.assertEqual(len(logs), 2)
        self.assertEqual(mock_post.call_count, 2)
        sent_payload = mock_post.call_args_list[0].kwargs["json"]
        self.assertEqual(sent_payload["message"]["token"], "fcm_android_token_001")
        self.assertEqual(
            sent_payload["message"]["data"]["notification_id"],
            str(notification.id),
        )
        self.assertIn("android", sent_payload["message"])
        self.assertTrue(
            all(
                log.provider == "fcm_v1"
                and log.status == PushDeliveryLog.Status.SENT
                and log.provider_message_id == "projects/demo/messages/12345"
                for log in logs
            )
        )

    def test_fcm_v1_unregistered_token_is_automatically_deactivated(self):
        from unittest.mock import MagicMock, patch
        from .models import PushDeliveryLog
        from .push import FCMv1PushProvider, dispatch_push_for_notification

        self.web_device.is_active = False
        self.web_device.save(update_fields=["is_active"])

        notification = create_notification(
            recipient=self.user,
            title="Token check",
            message="Testing unregistered token cleanup.",
            send_push=False,
        )

        mock_response = MagicMock()
        mock_response.status_code = 404
        mock_response.json.return_value = {
            "error": {
                "code": 404,
                "message": "Requested entity was not found.",
                "status": "NOT_FOUND",
                "details": [{"errorCode": "UNREGISTERED"}],
            }
        }

        provider = FCMv1PushProvider(
            project_id="demo-project",
            service_account_json='{"project_id": "demo-project"}',
        )

        with patch.object(
            provider, "_load_credentials", return_value="fake-oauth-token"
        ), patch("notifications.push.requests.post", return_value=mock_response):
            logs = dispatch_push_for_notification(
                notification.id,
                provider=provider,
            )

        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0].status, PushDeliveryLog.Status.FAILED)
        self.assertIn("UNREGISTERED", logs[0].error_message)
        self.android_device.refresh_from_db()
        self.assertFalse(self.android_device.is_active)

    def test_push_network_error_is_isolated_and_logged(self):
        from unittest.mock import patch
        import requests as req_lib
        from .models import PushDeliveryLog
        from .push import FCMv1PushProvider, dispatch_push_for_notification

        notification = create_notification(
            recipient=self.user,
            title="Timeout test",
            message="Should not raise on network timeout.",
            send_push=False,
        )

        provider = FCMv1PushProvider(
            project_id="demo-project",
            service_account_json='{"project_id": "demo-project"}',
        )

        with patch.object(
            provider, "_load_credentials", return_value="fake-oauth-token"
        ), patch(
            "notifications.push.requests.post",
            side_effect=req_lib.Timeout("FCM request timed out"),
        ):
            logs = dispatch_push_for_notification(
                notification.id,
                provider=provider,
            )

        self.assertEqual(len(logs), 2)
        self.assertTrue(
            all(log.status == PushDeliveryLog.Status.FAILED for log in logs)
        )
        self.android_device.refresh_from_db()
        self.assertTrue(self.android_device.is_active)

    def test_push_test_endpoint_and_delivery_logs_permissions(self):
        from django.test import override_settings

        with override_settings(PUSH_NOTIFICATION_BACKEND="console"):
            res = self.client.post(
                "/api/notifications/devices/test-push/",
                {"title": "Ping", "message": "Hello device"},
                format="json",
            )

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res.data["deliveries"]), 2)

        own_logs = self.client.get("/api/notifications/deliveries/")
        self.assertEqual(own_logs.status_code, status.HTTP_200_OK)
        self.assertEqual(len(own_logs.data), 2)

        self.client.force_authenticate(user=self.other_user)
        other_logs = self.client.get("/api/notifications/deliveries/")
        self.assertEqual(other_logs.status_code, status.HTTP_200_OK)
        self.assertEqual(len(other_logs.data), 0)

        no_device_res = self.client.post(
            "/api/notifications/devices/test-push/",
            {},
            format="json",
        )
        self.assertEqual(no_device_res.status_code, status.HTTP_400_BAD_REQUEST)

        self.client.force_authenticate(user=self.admin)
        admin_logs = self.client.get("/api/notifications/deliveries/")
        self.assertEqual(admin_logs.status_code, status.HTTP_200_OK)
        self.assertEqual(len(admin_logs.data), 2)

    def test_android_chat_push_payload_is_data_only_with_reply_and_mark_read(self):
        from .push import build_fcm_message_payload

        chat_notif = create_notification(
            recipient=self.user,
            notification_type=Notification.NotificationType.SYSTEM,
            title="New chat message",
            message="Apex Workshop: Your car is ready for pickup!",
            related_url="/chat/conversations/42/messages/",
            send_push=False,
            send_email=False,
        )

        android_payload = build_fcm_message_payload(
            chat_notif, self.android_device
        )["message"]
        self.assertNotIn("notification", android_payload)
        self.assertEqual(android_payload["android"]["priority"], "HIGH")
        data = android_payload["data"]
        self.assertEqual(data["category"], "CHAT")
        self.assertEqual(data["channel_id"], "smart_auto_care_chat")
        self.assertEqual(data["conversation_id"], "42")
        self.assertEqual(data["can_reply"], "true")
        self.assertEqual(data["can_mark_read"], "true")
        self.assertEqual(data["title"], "Apex Workshop")
        self.assertEqual(data["body"], "Your car is ready for pickup!")

        # Web/iOS devices still receive standard notification block
        web_payload = build_fcm_message_payload(
            chat_notif, self.web_device
        )["message"]
        self.assertIn("notification", web_payload)
        self.assertEqual(web_payload["notification"]["title"], "Apex Workshop")

    def test_android_alert_push_condenses_boilerplate_and_enables_mark_read(self):
        from .push import build_fcm_message_payload

        alert_notif = create_notification(
            recipient=self.user,
            notification_type=Notification.NotificationType.CUSTOMER_APPROVAL,
            title="Inspection ready for approval",
            message=(
                "The workshop has completed an inspection. "
                "Estimated cost: 4500.00. "
                "Please review and respond to the proposed work."
            ),
            related_url="/repairs/12",
            send_push=False,
            send_email=False,
        )

        payload = build_fcm_message_payload(
            alert_notif, self.android_device
        )["message"]
        data = payload["data"]
        self.assertEqual(data["channel_id"], "smart_auto_care_alerts")
        self.assertEqual(data["can_reply"], "false")
        self.assertEqual(data["can_mark_read"], "true")
        self.assertNotIn("Please review and respond", data["body"])
        self.assertIn("4500.00", data["body"])


class EmailNotificationDeliveryTests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="email_customer",
            email="email_customer@example.com",
            password="TestPass123!",
            first_name="Ali",
            last_name="Raza",
            role="CUSTOMER",
        )
        self.owner = User.objects.create_user(
            username="email_owner",
            email="email_owner@example.com",
            password="TestPass123!",
            role="WORKSHOP_OWNER",
        )
        self.client.force_authenticate(user=self.user)

    def test_create_notification_sends_email_on_commit(self):
        from django.core import mail
        from django.test import override_settings

        with override_settings(
            EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
            EMAIL_NOTIFICATIONS_ENABLED=True,
            PUSH_NOTIFICATION_BACKEND="disabled",
        ):
            mail.outbox.clear()
            with self.captureOnCommitCallbacks(execute=True):
                create_notification(
                    recipient=self.user,
                    notification_type=Notification.NotificationType.INVOICE,
                    title="Invoice generated",
                    message="Invoice INV-101 is ready.",
                    related_url="/billing/invoices/101",
                )

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, "[Smart Auto Care] Invoice generated")
        self.assertEqual(mail.outbox[0].to, ["email_customer@example.com"])
        self.assertIn("Invoice INV-101 is ready.", mail.outbox[0].body)
        self.assertIn("/billing/invoices/101", mail.outbox[0].body)

    def test_email_failure_is_isolated_and_does_not_raise(self):
        from unittest.mock import patch
        from django.test import override_settings
        from .email import send_email_for_notification

        notification = create_notification(
            recipient=self.user,
            title="SMTP down",
            message="Testing failure isolation.",
            send_push=False,
            send_email=False,
        )

        with override_settings(EMAIL_NOTIFICATIONS_ENABLED=True), patch(
            "notifications.email.send_mail",
            side_effect=OSError("SMTP connection refused"),
        ):
            sent = send_email_for_notification(notification.id)

        self.assertFalse(sent)

    def test_test_email_endpoint_sends_email_to_authenticated_user(self):
        from django.core import mail
        from django.test import override_settings

        with override_settings(
            EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
            EMAIL_NOTIFICATIONS_ENABLED=True,
        ):
            mail.outbox.clear()
            res = self.client.post(
                "/api/notifications/test-email/",
                {"title": "Gmail Check", "message": "Hello via Gmail SMTP"},
                format="json",
            )

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data["sent"])
        self.assertEqual(res.data["recipient"], "email_customer@example.com")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, "[Smart Auto Care] Gmail Check")

    def test_mechanic_invitation_sends_token_email_on_commit(self):
        from django.core import mail
        from django.test import override_settings
        from workshops.models import Workshop, WorkshopBranch

        workshop = Workshop.objects.create(
            owner=self.owner,
            name="Invite Auto",
        )
        branch = WorkshopBranch.objects.create(
            workshop=workshop,
            name="Main Branch",
            address="Street 1",
            city="Islamabad",
            is_primary=True,
        )

        self.client.force_authenticate(user=self.owner)
        with override_settings(
            EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
            EMAIL_NOTIFICATIONS_ENABLED=True,
            PUSH_NOTIFICATION_BACKEND="disabled",
        ):
            mail.outbox.clear()
            with self.captureOnCommitCallbacks(execute=True):
                res = self.client.post(
                    "/api/staff/invitations/",
                    {"branch_id": branch.id, "email": "newmech@example.com"},
                    format="json",
                )

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        token = res.data["acceptance_token"]
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["newmech@example.com"])
        self.assertIn(token, mail.outbox[0].body)
