
import base64
import tempfile
from unittest.mock import ANY, patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse


class WebsitePageTests(TestCase):

    def test_admin_login_page_loads(self):
        response = self.client.get(reverse("admin_login"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Admin Login")
        self.assertContains(response, "Email or Username")
        self.assertContains(response, "Password")
        self.assertContains(response, "Login")

    def test_admin_dashboard_redirects_without_login(self):
        response = self.client.get(reverse("admin_dashboard"))

        self.assertRedirects(response, reverse("admin_login"))

    def test_workshop_dashboard_redirects_without_login(self):
        response = self.client.get(reverse("workshop_dashboard"))

        self.assertRedirects(response, reverse("qr_pairing"))

    def test_qr_pairing_page_loads(self):
        response = self.client.get(reverse("qr_pairing"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Workshop Owner Login")
        self.assertContains(response, "QR Login")
        self.assertContains(response, "retry-button")
        self.assertContains(response, "qr-pairing.js")


class AdminAuthenticationTests(TestCase):

    @patch("website.views.backend_post")
    def test_admin_can_login_with_username(self, mock_backend):
        mock_backend.return_value = (
            200,
            {
                "token": "admin-test-token",
                "user": {
                    "id": 1,
                    "username": "admin",
                    "email": "admin@example.com",
                    "role": "ADMIN",
                },
            },
        )

        response = self.client.post(
            reverse("admin_login"),
            {
                "username": "admin",
                "password": "test-password",
            },
        )

        self.assertRedirects(
            response,
            reverse("admin_dashboard"),
            fetch_redirect_response=False,
        )

        session = self.client.session

        self.assertTrue(session["admin_authenticated"])
        self.assertEqual(
            session["admin_access_token"],
            "admin-test-token",
        )
        self.assertEqual(
            session["admin_user"]["role"],
            "ADMIN",
        )

        mock_backend.assert_called_once_with(
            "auth/login/",
            {
                "username": "admin",
                "password": "test-password",
            },
        )

    @patch("website.views.backend_post")
    def test_admin_can_login_with_email(self, mock_backend):
        mock_backend.return_value = (
            200,
            {
                "token": "admin-email-token",
                "user": {
                    "id": 1,
                    "username": "admin",
                    "email": "admin@example.com",
                    "role": "ADMIN",
                },
            },
        )

        response = self.client.post(
            reverse("admin_login"),
            {
                "username": "admin@example.com",
                "password": "test-password",
            },
        )

        self.assertRedirects(
            response,
            reverse("admin_dashboard"),
            fetch_redirect_response=False,
        )

        mock_backend.assert_called_once_with(
            "auth/login/",
            {
                "email": "admin@example.com",
                "password": "test-password",
            },
        )

    @patch("website.views.backend_post")
    def test_non_admin_account_cannot_access_admin_dashboard(
        self,
        mock_backend,
    ):
        mock_backend.return_value = (
            200,
            {
                "token": "customer-test-token",
                "user": {
                    "id": 2,
                    "username": "customer",
                    "email": "customer@example.com",
                    "role": "CUSTOMER",
                },
            },
        )

        response = self.client.post(
            reverse("admin_login"),
            {
                "username": "customer",
                "password": "test-password",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "This account does not have Admin access.",
        )

        session = self.client.session

        self.assertNotIn("admin_authenticated", session)
        self.assertNotIn("admin_access_token", session)

    @patch("website.views.backend_get")
    def test_authenticated_admin_can_open_dashboard(self, mock_backend):
        session = self.client.session
        session["admin_authenticated"] = True
        session["admin_access_token"] = "admin-test-token"
        session["admin_user"] = {
            "id": 1,
            "username": "admin",
            "role": "ADMIN",
        }
        session.save()

        mock_backend.side_effect = [
            (
                200,
                {
                    "id": 1,
                    "username": "admin",
                    "email": "admin@example.com",
                    "role": "ADMIN",
                },
            ),
            (200, []),
            (200, []),
            (200, []),
            (200, []),
            (200, {"unread_count": 0}),
            (200, []),
            (200, []),
            (200, []),
            (200, []),
        ]

        response = self.client.get(reverse("admin_dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Admin Dashboard")
        self.assertContains(response, "Dashboard Overview")

        mock_backend.assert_any_call(
            "auth/profile/",
            "admin-test-token",
        )

        mock_backend.assert_any_call(
            "workshops/admin/applications/",
            "admin-test-token",
        )

        mock_backend.assert_any_call(
            "auth/admin/users/",
            "admin-test-token",
        )

        mock_backend.assert_any_call(
            "workshops/admin/moderation/workshops/",
            "admin-test-token",
        )

        self.assertEqual(mock_backend.call_count, 10)

    @patch("website.views.backend_get")
    def test_dashboard_rejects_non_admin_profile(self, mock_backend):
        session = self.client.session
        session["admin_authenticated"] = True
        session["admin_access_token"] = "customer-test-token"
        session["admin_user"] = {
            "id": 2,
            "username": "customer",
            "role": "ADMIN",
        }
        session.save()

        mock_backend.return_value = (
            200,
            {
                "id": 2,
                "username": "customer",
                "role": "CUSTOMER",
            },
        )

        response = self.client.get(reverse("admin_dashboard"))

        self.assertRedirects(response, reverse("admin_login"))
        self.assertNotIn(
            "admin_authenticated",
            self.client.session,
        )

    def test_admin_logout_clears_website_session(self):
        session = self.client.session
        session["admin_authenticated"] = True
        session["admin_access_token"] = "admin-test-token"
        session["admin_user"] = {
            "id": 1,
            "username": "admin",
            "role": "ADMIN",
        }
        session.save()

        response = self.client.post(reverse("admin_logout"))

        self.assertRedirects(response, reverse("admin_login"))
        self.assertEqual(dict(self.client.session), {})

    def test_admin_logout_rejects_get_request(self):
        response = self.client.get(reverse("admin_logout"))

        self.assertEqual(response.status_code, 405)


class PairingEndpointTests(TestCase):

    @patch("website.views.backend_post")
    def test_pairing_generate_returns_real_qr_image(self, mock_backend):
        mock_backend.return_value = (
            201,
            {
                "code": "test-secure-pairing-code",
                "expires_in_seconds": 300,
            },
        )

        response = self.client.post(
            reverse("pairing_generate"),
            content_type="application/json",
            HTTP_X_CSRFTOKEN="test-csrf-token",
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertTrue(
            data["qr_image"].startswith("data:image/png;base64,")
        )
        self.assertEqual(data["expires_in_seconds"], 300)
        self.assertEqual(
            self.client.session["website_pairing_code"],
            "test-secure-pairing-code",
        )

        image_data = data["qr_image"].split(",", 1)[1]
        self.assertTrue(base64.b64decode(image_data))

    @patch("website.views.backend_post")
    def test_pairing_exchange_returns_pending_until_approval(
        self,
        mock_backend,
    ):
        session = self.client.session
        session["website_pairing_code"] = "test-pairing-code"
        session.save()

        mock_backend.return_value = (
            202,
            {"detail": "Approval is pending."},
        )

        response = self.client.post(
            reverse("pairing_exchange"),
            content_type="application/json",
            HTTP_X_CSRFTOKEN="test-csrf-token",
        )

        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.json()["status"], "pending")

    @patch("website.views.backend_post")
    def test_pairing_exchange_creates_workshop_owner_session(
        self,
        mock_backend,
    ):
        session = self.client.session
        session["website_pairing_code"] = "test-pairing-code"
        session.save()

        mock_backend.return_value = (
            200,
            {
                "token": "server-side-test-token",
                "user": {
                    "id": 1,
                    "username": "workshop-owner",
                    "role": "WORKSHOP_OWNER",
                },
            },
        )

        response = self.client.post(
            reverse("pairing_exchange"),
            content_type="application/json",
            HTTP_X_CSRFTOKEN="test-csrf-token",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "authenticated")
        self.assertNotIn("token", response.json())

        session = self.client.session

        self.assertEqual(
            session["website_access_token"],
            "server-side-test-token",
        )
        self.assertTrue(session["website_authenticated"])
        self.assertEqual(
            session["website_user"]["role"],
            "WORKSHOP_OWNER",
        )

    @patch("website.views.backend_post")
    def test_pairing_exchange_rejects_non_workshop_owner(
        self,
        mock_backend,
    ):
        session = self.client.session
        session["website_pairing_code"] = "test-pairing-code"
        session.save()

        mock_backend.return_value = (
            200,
            {
                "token": "test-token",
                "user": {
                    "id": 2,
                    "username": "customer",
                    "role": "CUSTOMER",
                },
            },
        )

        response = self.client.post(
            reverse("pairing_exchange"),
            content_type="application/json",
            HTTP_X_CSRFTOKEN="test-csrf-token",
        )

        self.assertEqual(response.status_code, 403)
        self.assertNotIn(
            "website_authenticated",
            self.client.session,
        )

    def test_pairing_exchange_requires_existing_pairing_session(self):
        response = self.client.post(
            reverse("pairing_exchange"),
            content_type="application/json",
            HTTP_X_CSRFTOKEN="test-csrf-token",
        )

        self.assertEqual(response.status_code, 400)


class WorkshopLogoutTests(TestCase):

    @patch("website.views.backend_post")
    def test_logout_clears_website_session_without_deleting_backend_token(
        self,
        mock_backend,
    ):
        session = self.client.session
        session["website_authenticated"] = True
        session["website_access_token"] = "test-backend-token"
        session["website_user"] = {
            "id": 1,
            "username": "workshop-owner",
            "role": "WORKSHOP_OWNER",
        }
        session.save()

        response = self.client.post(reverse("website_logout"))

        self.assertRedirects(response, reverse("qr_pairing"))
        self.assertEqual(dict(self.client.session), {})
        mock_backend.assert_not_called()

    def test_logout_rejects_get_request(self):
        response = self.client.get(reverse("website_logout"))

        self.assertEqual(response.status_code, 405)


class WorkshopServiceTests(TestCase):

    def setUp(self):
        session = self.client.session
        session["website_authenticated"] = True
        session["website_user"] = {
            "username": "workshop_owner",
            "role": "WORKSHOP_OWNER",
        }
        session["website_access_token"] = "workshop-test-token"
        session.save()

        self.valid_payload = {
            "name": "Oil Change",
            "description": "Engine oil replacement",
            "price": "2500.00",
            "estimated_duration_minutes": "45",
            "department": "2",
        }

    @patch("website.views.backend_authenticated_request")
    def test_service_add_sends_post_request(self, mock_backend):
        mock_backend.return_value = (201, {"id": 10})

        response = self.client.post(
            reverse("workshop_service_add", args=[5]),
            self.valid_payload,
        )

        self.assertRedirects(
            response,
            reverse("workshop_dashboard") + "#services",
            fetch_redirect_response=False,
        )

        mock_backend.assert_called_once_with(
            "workshops/branches/5/services/",
            "workshop-test-token",
            "POST",
            {
                "name": "Oil Change",
                "description": "Engine oil replacement",
                "price": "2500.00",
                "estimated_duration_minutes": 45,
                "department": 2,
            },
        )

    @patch("website.views.backend_authenticated_request")
    def test_service_edit_sends_patch_request(self, mock_backend):
        mock_backend.return_value = (200, {"id": 10})

        response = self.client.post(
            reverse("workshop_service_edit", args=[10]),
            self.valid_payload,
        )

        self.assertRedirects(
            response,
            reverse("workshop_dashboard") + "#services",
            fetch_redirect_response=False,
        )

        mock_backend.assert_called_once_with(
            "workshops/services/10/",
            "workshop-test-token",
            "PATCH",
            {
                "name": "Oil Change",
                "description": "Engine oil replacement",
                "price": "2500.00",
                "estimated_duration_minutes": 45,
                "department": 2,
            },
        )

    @patch("website.views.backend_authenticated_request")
    def test_service_deactivate_sends_delete_request(self, mock_backend):
        mock_backend.return_value = (204, {})

        response = self.client.post(
            reverse("workshop_service_deactivate", args=[10])
        )

        self.assertRedirects(
            response,
            reverse("workshop_dashboard") + "#services",
            fetch_redirect_response=False,
        )

        mock_backend.assert_called_once_with(
            "workshops/services/10/",
            "workshop-test-token",
            "DELETE",
        )

    @patch("website.views.backend_authenticated_request")
    def test_missing_service_name_blocks_backend_request(self, mock_backend):
        payload = self.valid_payload.copy()
        payload["name"] = ""

        response = self.client.post(
            reverse("workshop_service_add", args=[5]),
            payload,
        )

        self.assertRedirects(
            response,
            reverse("workshop_dashboard") + "#services",
            fetch_redirect_response=False,
        )
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_invalid_service_price_blocks_backend_request(self, mock_backend):
        payload = self.valid_payload.copy()
        payload["price"] = "-100"

        response = self.client.post(
            reverse("workshop_service_add", args=[5]),
            payload,
        )

        self.assertRedirects(
            response,
            reverse("workshop_dashboard") + "#services",
            fetch_redirect_response=False,
        )
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_invalid_service_duration_blocks_backend_request(self, mock_backend):
        payload = self.valid_payload.copy()
        payload["estimated_duration_minutes"] = "0"

        response = self.client.post(
            reverse("workshop_service_add", args=[5]),
            payload,
        )

        self.assertRedirects(
            response,
            reverse("workshop_dashboard") + "#services",
            fetch_redirect_response=False,
        )
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_missing_access_token_clears_session(self, mock_backend):
        session = self.client.session
        session.pop("website_access_token")
        session.save()

        response = self.client.post(
            reverse("workshop_service_add", args=[5]),
            self.valid_payload,
        )

        self.assertRedirects(
        response,
        reverse("qr_pairing"),
        fetch_redirect_response=False,
        )
        self.assertEqual(dict(self.client.session), {})
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_backend_unauthorized_response_clears_session(self, mock_backend):
        mock_backend.return_value = (401, {"detail": "Unauthorized"})

        response = self.client.post(
            reverse("workshop_service_add", args=[5]),
            self.valid_payload,
        )

        self.assertRedirects(
            response,
            reverse("qr_pairing"),
            fetch_redirect_response=False,
        )
        self.assertEqual(dict(self.client.session), {})

    @patch("website.views.backend_authenticated_request")
    def test_backend_validation_error_returns_to_services(self, mock_backend):
        mock_backend.return_value = (
            400,
            {"name": ["A service with this name already exists."]},
        )

        response = self.client.post(
            reverse("workshop_service_add", args=[5]),
            self.valid_payload,
        )

        self.assertRedirects(
            response,
            reverse("workshop_dashboard") + "#services",
            fetch_redirect_response=False,
        )

    @patch("website.views.backend_authenticated_request")
    def test_service_add_rejects_get_request(self, mock_backend):
        response = self.client.get(
            reverse("workshop_service_add", args=[5])
        )

        self.assertEqual(response.status_code, 405)
        mock_backend.assert_not_called()

class WorkshopProfileTests(TestCase):

    def setUp(self):
        session = self.client.session
        session["website_authenticated"] = True
        session["website_user"] = {
            "username": "workshop_owner",
            "role": "WORKSHOP_OWNER",
        }
        session["website_access_token"] = "workshop-test-token"
        session.save()

        self.valid_payload = {
            "name": "Auto Care Workshop",
            "description": "Professional vehicle maintenance",
            "email": "workshop@example.com",
            "phone": "03001234567",
        }

    @patch("website.views.backend_authenticated_request")
    def test_profile_edit_sends_patch_request(self, mock_backend):
        mock_backend.return_value = (200, {"id": 5})

        response = self.client.post(
            reverse("workshop_profile_edit", args=[5]),
            self.valid_payload,
        )

        self.assertRedirects(
            response,
            reverse("workshop_dashboard") + "#workshop-profile",
            fetch_redirect_response=False,
        )

        mock_backend.assert_called_once_with(
            "workshops/5/",
            "workshop-test-token",
            "PATCH",
            self.valid_payload,
        )

        messages = list(response.wsgi_request._messages)
        self.assertEqual(
            str(messages[0]),
            "Workshop profile updated successfully.",
        )

    @patch("website.views.backend_authenticated_request")
    def test_unauthenticated_profile_edit_redirects_to_qr(
        self,
        mock_backend,
    ):
        self.client.session.flush()

        response = self.client.post(
            reverse("workshop_profile_edit", args=[5]),
            self.valid_payload,
        )

        self.assertRedirects(
            response,
            reverse("qr_pairing"),
            fetch_redirect_response=False,
        )
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_non_workshop_owner_profile_edit_clears_session(
        self,
        mock_backend,
    ):
        session = self.client.session
        session["website_user"] = {
            "username": "customer",
            "role": "CUSTOMER",
        }
        session.save()

        response = self.client.post(
            reverse("workshop_profile_edit", args=[5]),
            self.valid_payload,
        )

        self.assertRedirects(
            response,
            reverse("qr_pairing"),
            fetch_redirect_response=False,
        )
        self.assertEqual(dict(self.client.session), {})
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_missing_profile_name_blocks_backend_request(
        self,
        mock_backend,
    ):
        payload = self.valid_payload.copy()
        payload["name"] = ""

        response = self.client.post(
            reverse("workshop_profile_edit", args=[5]),
            payload,
        )

        self.assertRedirects(
            response,
            reverse("workshop_dashboard") + "#workshop-profile",
            fetch_redirect_response=False,
        )
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_missing_access_token_clears_session(
        self,
        mock_backend,
    ):
        session = self.client.session
        session.pop("website_access_token")
        session.save()

        response = self.client.post(
            reverse("workshop_profile_edit", args=[5]),
            self.valid_payload,
        )

        self.assertRedirects(
            response,
            reverse("qr_pairing"),
            fetch_redirect_response=False,
        )
        self.assertEqual(dict(self.client.session), {})
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_backend_unauthorized_response_clears_session(
        self,
        mock_backend,
    ):
        mock_backend.return_value = (
            401,
            {"detail": "Unauthorized"},
        )

        response = self.client.post(
            reverse("workshop_profile_edit", args=[5]),
            self.valid_payload,
        )

        self.assertRedirects(
            response,
            reverse("qr_pairing"),
            fetch_redirect_response=False,
        )
        self.assertEqual(dict(self.client.session), {})

    @patch("website.views.backend_authenticated_request")
    def test_backend_validation_error_returns_to_profile(
        self,
        mock_backend,
    ):
        mock_backend.return_value = (
            400,
            {"email": ["Enter a valid email address."]},
        )

        response = self.client.post(
            reverse("workshop_profile_edit", args=[5]),
            self.valid_payload,
        )

        self.assertRedirects(
            response,
            reverse("workshop_dashboard") + "#workshop-profile",
            fetch_redirect_response=False,
        )

    @patch("website.views.backend_authenticated_request")
    def test_profile_edit_rejects_get_request(self, mock_backend):
        response = self.client.get(
            reverse("workshop_profile_edit", args=[5])
        )

        self.assertEqual(response.status_code, 405)
        mock_backend.assert_not_called()


class WorkshopCreateTests(TestCase):

    def setUp(self):
        session = self.client.session
        session["website_authenticated"] = True
        session["website_user"] = {
            "username": "workshop_owner",
            "role": "WORKSHOP_OWNER",
        }
        session["website_access_token"] = "workshop-test-token"
        session.save()

        self.valid_payload = {
            "name": "Auto Care Workshop",
            "description": "Professional vehicle maintenance",
            "email": "workshop@example.com",
            "phone": "03001234567",
        }

    def assert_workshop_redirect(self, response):
        self.assertRedirects(
            response,
            reverse("workshop_dashboard") + "#workshop-profile",
            fetch_redirect_response=False,
        )

    @patch("website.views.backend_authenticated_request")
    def test_owner_cannot_bypass_workshop_approval(self, mock_backend):
        response = self.client.post(
            reverse("workshop_create"),
            self.valid_payload,
        )

        self.assert_workshop_redirect(response)
        mock_backend.assert_not_called()

        messages = list(response.wsgi_request._messages)
        self.assertTrue(
            any(
                "Direct workshop creation is disabled" in str(message)
                for message in messages
            )
        )

    @patch("website.views.backend_authenticated_request")
    def test_create_rejects_missing_workshop_name(self, mock_backend):
        payload = self.valid_payload.copy()
        payload["name"] = "   "

        response = self.client.post(
            reverse("workshop_create"),
            payload,
        )

        self.assert_workshop_redirect(response)
        mock_backend.assert_not_called()

        messages = list(response.wsgi_request._messages)
        self.assertTrue(
            any(
                str(message) == "Workshop name is required."
                for message in messages
            )
        )

    @patch("website.views.backend_authenticated_request")
    def test_create_rejects_name_longer_than_150_characters(
        self,
        mock_backend,
    ):
        payload = self.valid_payload.copy()
        payload["name"] = "A" * 151

        response = self.client.post(
            reverse("workshop_create"),
            payload,
        )

        self.assert_workshop_redirect(response)
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_create_rejects_get_request(self, mock_backend):
        response = self.client.get(reverse("workshop_create"))

        self.assertEqual(response.status_code, 405)
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_create_redirects_without_authenticated_session(
        self,
        mock_backend,
    ):
        self.client.session.flush()

        response = self.client.post(
            reverse("workshop_create"),
            self.valid_payload,
        )

        self.assertRedirects(
            response,
            reverse("qr_pairing"),
            fetch_redirect_response=False,
        )
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_create_rejects_non_workshop_owner(
        self,
        mock_backend,
    ):
        session = self.client.session
        session["website_user"] = {
            "username": "customer",
            "role": "CUSTOMER",
        }
        session.save()

        response = self.client.post(
            reverse("workshop_create"),
            self.valid_payload,
        )

        self.assertRedirects(
            response,
            reverse("qr_pairing"),
            fetch_redirect_response=False,
        )
        self.assertEqual(dict(self.client.session), {})
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_create_rejects_missing_access_token(
        self,
        mock_backend,
    ):
        session = self.client.session
        session.pop("website_access_token")
        session.save()

        response = self.client.post(
            reverse("workshop_create"),
            self.valid_payload,
        )

        self.assertRedirects(
            response,
            reverse("qr_pairing"),
            fetch_redirect_response=False,
        )
        self.assertEqual(dict(self.client.session), {})
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_create_does_not_call_backend(self, mock_backend):
        response = self.client.post(
            reverse("workshop_create"),
            self.valid_payload,
        )

        self.assert_workshop_redirect(response)
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_create_does_not_submit_to_backend(self, mock_backend):
        response = self.client.post(
            reverse("workshop_create"),
            self.valid_payload,
        )

        self.assert_workshop_redirect(response)
        mock_backend.assert_not_called()



class WorkshopBookingTests(TestCase):

    def setUp(self):
        session = self.client.session
        session["website_authenticated"] = True
        session["website_user"] = {
            "username": "workshop_owner",
            "role": "WORKSHOP_OWNER",
        }
        session["website_access_token"] = "workshop-test-token"
        session.save()

    def assert_booking_redirect(self, response):
        self.assertRedirects(
            response,
            reverse("workshop_dashboard") + "#bookings",
            fetch_redirect_response=False,
        )

    @patch("website.views.backend_authenticated_request")
    def test_booking_confirm_sends_post_request(self, mock_backend):
        mock_backend.return_value = (200, {"message": "Confirmed"})

        response = self.client.post(
            reverse("workshop_booking_confirm", args=[15]),
            {"scheduled_datetime": "2026-12-08T10:30"},
        )

        self.assert_booking_redirect(response)
        mock_backend.assert_called_once_with(
            "appointments/15/confirm/",
            "workshop-test-token",
            "POST",
            {"scheduled_datetime": "2026-12-08T10:30"},
        )

    @patch("website.views.backend_authenticated_request")
    def test_booking_reject_sends_post_request(self, mock_backend):
        mock_backend.return_value = (200, {"message": "Rejected"})

        response = self.client.post(
            reverse("workshop_booking_reject", args=[15]),
            {"reason": "Workshop is fully booked."},
        )

        self.assert_booking_redirect(response)
        mock_backend.assert_called_once_with(
            "appointments/15/reject/",
            "workshop-test-token",
            "POST",
            {"reason": "Workshop is fully booked."},
        )

    @patch("website.views.backend_authenticated_request")
    def test_booking_cancel_sends_post_request(self, mock_backend):
        mock_backend.return_value = (200, {"message": "Cancelled"})

        response = self.client.post(
            reverse("workshop_booking_cancel", args=[15]),
            {"reason": "Customer requested cancellation."},
        )

        self.assert_booking_redirect(response)
        mock_backend.assert_called_once_with(
            "appointments/15/cancel/",
            "workshop-test-token",
            "POST",
            {"reason": "Customer requested cancellation."},
        )

    @patch("website.views.backend_authenticated_request")
    def test_booking_alternative_sends_post_request(self, mock_backend):
        mock_backend.return_value = (200, {"message": "Alternative proposed"})

        response = self.client.post(
            reverse("workshop_booking_alternative", args=[15]),
            {"proposed_datetime": "2026-12-09T11:00"},
        )

        self.assert_booking_redirect(response)
        mock_backend.assert_called_once_with(
            "appointments/15/alternatives/",
            "workshop-test-token",
            "POST",
            {"proposed_datetime": "2026-12-09T11:00"},
        )

    @patch("website.views.backend_authenticated_request")
    def test_booking_assign_mechanic_sends_post_request(self, mock_backend):
        mock_backend.return_value = (200, {"message": "Mechanic assigned"})

        response = self.client.post(
            reverse("workshop_booking_assign_mechanic", args=[15]),
            {"mechanic_id": "12"},
        )

        self.assert_booking_redirect(response)
        mock_backend.assert_called_once_with(
            "appointments/15/assign-mechanic/",
            "workshop-test-token",
            "POST",
            {"mechanic_id": 12},
        )

    @patch("website.views.backend_authenticated_request")
    def test_booking_start_sends_post_request(self, mock_backend):
        mock_backend.return_value = (200, {"message": "Service started"})

        response = self.client.post(
            reverse("workshop_booking_start", args=[15])
        )

        self.assert_booking_redirect(response)
        mock_backend.assert_called_once_with(
            "appointments/15/start/",
            "workshop-test-token",
            "POST",
            {},
        )

    @patch("website.views.backend_authenticated_request")
    def test_booking_complete_sends_post_request(self, mock_backend):
        mock_backend.return_value = (200, {"message": "Service completed"})

        response = self.client.post(
            reverse("workshop_booking_complete", args=[15])
        )

        self.assert_booking_redirect(response)
        mock_backend.assert_called_once_with(
            "appointments/15/complete/",
            "workshop-test-token",
            "POST",
            {},
        )

    @patch("website.views.backend_authenticated_request")
    def test_missing_confirmation_datetime_blocks_request(self, mock_backend):
        response = self.client.post(
            reverse("workshop_booking_confirm", args=[15]),
            {"scheduled_datetime": ""},
        )

        self.assert_booking_redirect(response)
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_missing_rejection_reason_blocks_request(self, mock_backend):
        response = self.client.post(
            reverse("workshop_booking_reject", args=[15]),
            {"reason": ""},
        )

        self.assert_booking_redirect(response)
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_missing_alternative_datetime_blocks_request(self, mock_backend):
        response = self.client.post(
            reverse("workshop_booking_alternative", args=[15]),
            {"proposed_datetime": ""},
        )

        self.assert_booking_redirect(response)
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_invalid_mechanic_id_blocks_request(self, mock_backend):
        response = self.client.post(
            reverse("workshop_booking_assign_mechanic", args=[15]),
            {"mechanic_id": "invalid"},
        )

        self.assert_booking_redirect(response)
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_non_workshop_owner_cannot_modify_bookings(self, mock_backend):
        session = self.client.session
        session["website_user"] = {
            "username": "customer",
            "role": "CUSTOMER",
        }
        session.save()

        response = self.client.post(
            reverse("workshop_booking_cancel", args=[15])
        )

        self.assertRedirects(
            response,
            reverse("qr_pairing"),
            fetch_redirect_response=False,
        )
        self.assertEqual(dict(self.client.session), {})
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_missing_booking_token_clears_session(self, mock_backend):
        session = self.client.session
        session.pop("website_access_token")
        session.save()

        response = self.client.post(
            reverse("workshop_booking_start", args=[15])
        )

        self.assertRedirects(
            response,
            reverse("qr_pairing"),
            fetch_redirect_response=False,
        )
        self.assertEqual(dict(self.client.session), {})
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_booking_unauthorized_response_clears_session(self, mock_backend):
        mock_backend.return_value = (
            401,
            {"detail": "Unauthorized"},
        )

        response = self.client.post(
            reverse("workshop_booking_start", args=[15])
        )

        self.assertRedirects(
            response,
            reverse("qr_pairing"),
            fetch_redirect_response=False,
        )
        self.assertEqual(dict(self.client.session), {})

    @patch("website.views.backend_authenticated_request")
    def test_booking_action_rejects_get_request(self, mock_backend):
        response = self.client.get(
            reverse("workshop_booking_confirm", args=[15])
        )

        self.assertEqual(response.status_code, 405)
        mock_backend.assert_not_called()

class WorkshopBranchTests(TestCase):

    def setUp(self):
        session = self.client.session
        session["website_authenticated"] = True
        session["website_user"] = {
            "username": "workshop_owner",
            "role": "WORKSHOP_OWNER",
        }
        session["website_access_token"] = "workshop-test-token"
        session.save()

        self.valid_payload = {
            "name": "Main Branch",
            "address": "Commercial Market, Rawalpindi",
            "city": "Rawalpindi",
            "phone": "03001234567",
            "email": "branch@example.com",
            "is_primary": "on",
        }

    def assert_branch_redirect(self, response):
        self.assertRedirects(
            response,
            reverse("workshop_dashboard") + "#workshop-profile",
            fetch_redirect_response=False,
        )

    @patch("website.views.backend_authenticated_request")
    def test_branch_add_sends_post_request(self, mock_backend):
        mock_backend.return_value = (201, {"id": 10})

        response = self.client.post(
            reverse("workshop_branch_add", args=[5]),
            self.valid_payload,
        )

        self.assert_branch_redirect(response)

        mock_backend.assert_called_once_with(
            "workshops/5/branches/",
            "workshop-test-token",
            "POST",
            {
                "name": "Main Branch",
                "address": "Commercial Market, Rawalpindi",
                "city": "Rawalpindi",
                "phone": "03001234567",
                "email": "branch@example.com",
                "is_primary": True,
            },
        )

    @patch("website.views.backend_authenticated_request")
    def test_branch_edit_sends_patch_request(self, mock_backend):
        mock_backend.return_value = (200, {"id": 10})

        response = self.client.post(
            reverse("workshop_branch_edit", args=[10]),
            self.valid_payload,
        )

        self.assert_branch_redirect(response)

        mock_backend.assert_called_once_with(
            "workshops/branches/10/",
            "workshop-test-token",
            "PATCH",
            {
                "name": "Main Branch",
                "address": "Commercial Market, Rawalpindi",
                "city": "Rawalpindi",
                "phone": "03001234567",
                "email": "branch@example.com",
                "is_primary": True,
            },
        )

    @patch("website.views.backend_authenticated_request")
    def test_branch_edit_can_unset_primary_branch(self, mock_backend):
        mock_backend.return_value = (200, {"id": 10})

        payload = self.valid_payload.copy()
        payload.pop("is_primary")

        response = self.client.post(
            reverse("workshop_branch_edit", args=[10]),
            payload,
        )

        self.assert_branch_redirect(response)

        mock_backend.assert_called_once_with(
            "workshops/branches/10/",
            "workshop-test-token",
            "PATCH",
            {
                "name": "Main Branch",
                "address": "Commercial Market, Rawalpindi",
                "city": "Rawalpindi",
                "phone": "03001234567",
                "email": "branch@example.com",
                "is_primary": False,
            },
        )

    @patch("website.views.backend_authenticated_request")
    def test_branch_deactivate_sends_delete_request(self, mock_backend):
        mock_backend.return_value = (204, {})

        response = self.client.post(
            reverse("workshop_branch_deactivate", args=[10])
        )

        self.assert_branch_redirect(response)

        mock_backend.assert_called_once_with(
            "workshops/branches/10/",
            "workshop-test-token",
            "DELETE",
        )

    @patch("website.views.backend_authenticated_request")
    def test_missing_branch_name_blocks_backend_request(self, mock_backend):
        payload = self.valid_payload.copy()
        payload["name"] = ""

        response = self.client.post(
            reverse("workshop_branch_add", args=[5]),
            payload,
        )

        self.assert_branch_redirect(response)
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_branch_name_over_maximum_length_is_rejected(
        self,
        mock_backend,
    ):
        payload = self.valid_payload.copy()
        payload["name"] = "B" * 151

        response = self.client.post(
            reverse("workshop_branch_add", args=[5]),
            payload,
        )

        self.assert_branch_redirect(response)
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_branch_city_over_maximum_length_is_rejected(
        self,
        mock_backend,
    ):
        payload = self.valid_payload.copy()
        payload["city"] = "C" * 101

        response = self.client.post(
            reverse("workshop_branch_add", args=[5]),
            payload,
        )

        self.assert_branch_redirect(response)
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_branch_phone_over_maximum_length_is_rejected(
        self,
        mock_backend,
    ):
        payload = self.valid_payload.copy()
        payload["phone"] = "1" * 31

        response = self.client.post(
            reverse("workshop_branch_add", args=[5]),
            payload,
        )

        self.assert_branch_redirect(response)
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_invalid_branch_email_blocks_backend_request(
        self,
        mock_backend,
    ):
        payload = self.valid_payload.copy()
        payload["email"] = "invalid-email"

        response = self.client.post(
            reverse("workshop_branch_add", args=[5]),
            payload,
        )

        self.assert_branch_redirect(response)
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_non_workshop_owner_cannot_modify_branches(
        self,
        mock_backend,
    ):
        session = self.client.session
        session["website_user"] = {
            "username": "customer",
            "role": "CUSTOMER",
        }
        session.save()

        response = self.client.post(
            reverse("workshop_branch_add", args=[5]),
            self.valid_payload,
        )

        self.assertRedirects(
            response,
            reverse("qr_pairing"),
            fetch_redirect_response=False,
        )
        self.assertEqual(dict(self.client.session), {})
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_missing_branch_token_clears_session(self, mock_backend):
        session = self.client.session
        session.pop("website_access_token")
        session.save()

        response = self.client.post(
            reverse("workshop_branch_add", args=[5]),
            self.valid_payload,
        )

        self.assertRedirects(
            response,
            reverse("qr_pairing"),
            fetch_redirect_response=False,
        )
        self.assertEqual(dict(self.client.session), {})
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_branch_unauthorized_response_clears_session(
        self,
        mock_backend,
    ):
        mock_backend.return_value = (
            401,
            {"detail": "Unauthorized"},
        )

        response = self.client.post(
            reverse("workshop_branch_add", args=[5]),
            self.valid_payload,
        )

        self.assertRedirects(
            response,
            reverse("qr_pairing"),
            fetch_redirect_response=False,
        )
        self.assertEqual(dict(self.client.session), {})

    @patch("website.views.backend_authenticated_request")
    def test_branch_add_rejects_get_request(self, mock_backend):
        response = self.client.get(
            reverse("workshop_branch_add", args=[5])
        )

        self.assertEqual(response.status_code, 405)
        mock_backend.assert_not_called()

class WorkshopOwnerAuthenticationTests(TestCase):

    def setUp(self):
        self.registration_data = {
            "username": "new_workshop_owner",
            "email": "owner@example.com",
            "first_name": "Test",
            "last_name": "Owner",
            "password": "StrongPass123",
            "password_confirm": "StrongPass123",
            "business_name": "Test Auto Workshop",
            "business_email": "workshop@example.com",
            "business_phone": "03001234567",
            "business_address": "Main Road",
            "city": "Rawalpindi",
            "description": "Test workshop",
        }

    @patch("website.views.backend_post")
    def test_workshop_owner_can_login_with_username(self, mock_backend):
        mock_backend.return_value = (
            200,
            {
                "token": "workshop-token",
                "user": {
                    "id": 10,
                    "username": "owner",
                    "email": "owner@example.com",
                    "role": "WORKSHOP_OWNER",
                },
            },
        )

        response = self.client.post(
            reverse("workshop_owner_login"),
            {
                "username": "owner",
                "password": "StrongPass123",
            },
        )

        self.assertRedirects(
            response,
            reverse("workshop_dashboard"),
            fetch_redirect_response=False,
        )

        self.assertTrue(self.client.session["website_authenticated"])
        self.assertEqual(
            self.client.session["website_access_token"],
            "workshop-token",
        )
        self.assertEqual(
            self.client.session["website_user"]["role"],
            "WORKSHOP_OWNER",
        )

        mock_backend.assert_called_once_with(
            "auth/login/",
            {
                "username": "owner",
                "password": "StrongPass123",
            },
        )

    @patch("website.views.backend_post")
    def test_workshop_owner_can_login_with_email(self, mock_backend):
        mock_backend.return_value = (
            200,
            {
                "token": "workshop-token",
                "user": {
                    "id": 10,
                    "username": "owner",
                    "email": "owner@example.com",
                    "role": "WORKSHOP_OWNER",
                },
            },
        )

        response = self.client.post(
            reverse("workshop_owner_login"),
            {
                "username": "owner@example.com",
                "password": "StrongPass123",
            },
        )

        self.assertRedirects(
            response,
            reverse("workshop_dashboard"),
            fetch_redirect_response=False,
        )

        mock_backend.assert_called_once_with(
            "auth/login/",
            {
                "email": "owner@example.com",
                "password": "StrongPass123",
            },
        )

    @patch("website.views.backend_post")
    def test_non_workshop_owner_cannot_login(self, mock_backend):
        mock_backend.return_value = (
            200,
            {
                "token": "customer-token",
                "user": {
                    "id": 11,
                    "username": "customer",
                    "role": "CUSTOMER",
                },
            },
        )

        response = self.client.post(
            reverse("workshop_owner_login"),
            {
                "username": "customer",
                "password": "StrongPass123",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.url,
            reverse("workshop_application_status"),
        )
        self.assertTrue(self.client.session.get("website_authenticated"))
        self.assertEqual(
            self.client.session.get("website_user", {}).get("role"),
            "CUSTOMER",
        )

    @patch("website.views.backend_post")
    def test_workshop_login_requires_credentials(self, mock_backend):
        response = self.client.post(
            reverse("workshop_owner_login"),
            {
                "username": "",
                "password": "",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Please enter your email/username and password.",
        )
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    @patch("website.views.backend_post")
    def test_workshop_registration_submits_application(
        self,
        mock_backend_post,
        mock_authenticated_request,
    ):
        mock_backend_post.side_effect = [
            (201, {"id": 20}),
            (
                200,
                {
                    "token": "new-customer-token",
                    "user": {
                        "id": 20,
                        "username": "new_workshop_owner",
                        "email": "owner@example.com",
                        "role": "CUSTOMER",
                    },
                },
            ),
        ]

        mock_authenticated_request.return_value = (
            201,
            {"id": 30, "status": "PENDING"},
        )

        business_document = SimpleUploadedFile(
            "workshop-proof.pdf",
            b"%PDF-1.4 test document",
            content_type="application/pdf",
        )
        registration_payload = self.registration_data.copy()
        registration_payload["business_document"] = business_document

        with tempfile.TemporaryDirectory() as tmpdir:
            with override_settings(APPLICATION_DOCUMENTS_DIR=tmpdir):
                response = self.client.post(
                    reverse("workshop_owner_register"),
                    registration_payload,
                )

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Your account and workshop application have been submitted successfully.",
        )
        self.assertContains(response, "pending")

        self.assertEqual(mock_backend_post.call_count, 2)

        mock_backend_post.assert_any_call(
            "auth/register/",
            {
                "username": "new_workshop_owner",
                "email": "owner@example.com",
                "first_name": "Test",
                "last_name": "Owner",
                "password": "StrongPass123",
                "password_confirm": "StrongPass123",
            },
        )

        mock_backend_post.assert_any_call(
            "auth/login/",
            {
                "email": "owner@example.com",
                "password": "StrongPass123",
            },
        )

        mock_authenticated_request.assert_called_once_with(
            "workshops/applications/",
            "new-customer-token",
            "POST",
            {
                "business_name": "Test Auto Workshop",
                "business_email": "workshop@example.com",
                "business_phone": "03001234567",
                "business_address": "Main Road",
                "city": "Rawalpindi",
                "description": "Test workshop",
                "business_document": ANY,
            },
        )

    @patch("website.views.backend_post")
    def test_registration_rejects_password_mismatch(self, mock_backend):
        payload = self.registration_data.copy()
        payload["password_confirm"] = "DifferentPass123"

        response = self.client.post(
            reverse("workshop_owner_register"),
            payload,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Passwords do not match.")
        mock_backend.assert_not_called()

    @patch("website.views.backend_post")
    def test_registration_rejects_short_password(self, mock_backend):
        payload = self.registration_data.copy()
        payload["password"] = "short"
        payload["password_confirm"] = "short"

        response = self.client.post(
            reverse("workshop_owner_register"),
            payload,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Password must contain at least 8 characters.",
        )
        mock_backend.assert_not_called()

    @patch("website.views.backend_post")
    def test_registration_requires_all_required_fields(self, mock_backend):
        payload = self.registration_data.copy()
        payload["business_name"] = ""

        response = self.client.post(
            reverse("workshop_owner_register"),
            payload,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Please complete all required fields.",
        )
        mock_backend.assert_not_called()


class AdminWorkshopApplicationReviewTests(TestCase):

    def setUp(self):
        session = self.client.session
        session["admin_authenticated"] = True
        session["admin_access_token"] = "admin-test-token"
        session["admin_user"] = {
            "id": 1,
            "username": "admin",
            "role": "ADMIN",
        }
        session.save()

    def review(self, payload):
        return self.client.post(
            reverse(
                "admin_workshop_application_review",
                args=[25],
            ),
            data=payload,
            content_type="application/json",
        )

    @patch("website.views.backend_authenticated_request")
    def test_admin_can_approve_workshop_application(self, mock_backend):
        mock_backend.return_value = (
            200,
            {"message": "Approved"},
        )

        response = self.review('{"status": "APPROVED"}')

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["success"])

        mock_backend.assert_called_once_with(
            "workshops/admin/applications/25/review/",
            "admin-test-token",
            "PATCH",
            {
                "status": "APPROVED",
                "admin_note": "",
            },
        )

    @patch("website.views.backend_authenticated_request")
    def test_admin_can_reject_with_reason(self, mock_backend):
        mock_backend.return_value = (
            200,
            {"message": "Rejected"},
        )

        response = self.review(
            '{"status": "REJECTED", "admin_note": "Invalid documents"}'
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["success"])

        mock_backend.assert_called_once_with(
            "workshops/admin/applications/25/review/",
            "admin-test-token",
            "PATCH",
            {
                "status": "REJECTED",
                "admin_note": "Invalid documents",
            },
        )

    @patch("website.views.backend_authenticated_request")
    def test_admin_cannot_reject_without_reason(self, mock_backend):
        response = self.review('{"status": "REJECTED"}')

        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["success"])
        self.assertEqual(
            response.json()["message"],
            "Please provide a rejection reason.",
        )
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_admin_review_rejects_invalid_status(self, mock_backend):
        response = self.review('{"status": "PENDING"}')

        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["success"])
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_admin_review_rejects_invalid_json(self, mock_backend):
        response = self.review('invalid-json')

        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["success"])
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_admin_review_requires_authenticated_session(self, mock_backend):
        session = self.client.session
        session.flush()

        response = self.review('{"status": "APPROVED"}')

        self.assertEqual(response.status_code, 401)
        self.assertFalse(response.json()["success"])
        mock_backend.assert_not_called()

    @patch("website.views.backend_authenticated_request")
    def test_admin_review_returns_backend_error(self, mock_backend):
        mock_backend.return_value = (
            400,
            {"detail": "Application cannot be reviewed."},
        )

        response = self.review('{"status": "APPROVED"}')

        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["success"])
        mock_backend.assert_called_once()


class WorkshopExtendedFeaturesTests(TestCase):

    def setUp(self):
        session = self.client.session
        session["website_authenticated"] = True
        session["website_user"] = {
            "id": 10,
            "username": "owner1",
            "email": "owner@example.com",
            "first_name": "Ali",
            "role": "WORKSHOP_OWNER",
        }
        session["website_access_token"] = "owner-token"
        session.save()

    @patch("website.views.backend_authenticated_request")
    def test_department_add_edit_deactivate(self, mock_backend):
        mock_backend.return_value = (201, {"id": 4, "name": "Engine"})
        res = self.client.post(
            reverse("workshop_department_add", args=[2]),
            {"name": "Engine", "description": "Engine diagnostics"},
        )
        self.assertRedirects(
            res, reverse("workshop_dashboard") + "#workshop-management", fetch_redirect_response=False
        )
        mock_backend.assert_called_once_with(
            "workshops/branches/2/departments/",
            "owner-token",
            "POST",
            {"name": "Engine", "description": "Engine diagnostics"},
        )

        mock_backend.reset_mock()
        mock_backend.return_value = (200, {"id": 4, "name": "Engine & AC"})
        res = self.client.post(
            reverse("workshop_department_edit", args=[4]),
            {"name": "Engine & AC", "description": "Updated"},
        )
        self.assertRedirects(
            res, reverse("workshop_dashboard") + "#workshop-management", fetch_redirect_response=False
        )
        mock_backend.assert_called_once_with(
            "workshops/departments/4/",
            "owner-token",
            "PATCH",
            {"name": "Engine & AC", "description": "Updated"},
        )

        mock_backend.reset_mock()
        mock_backend.return_value = (204, {})
        res = self.client.post(reverse("workshop_department_deactivate", args=[4]))
        self.assertRedirects(
            res, reverse("workshop_dashboard") + "#workshop-management", fetch_redirect_response=False
        )
        mock_backend.assert_called_once_with(
            "workshops/departments/4/",
            "owner-token",
            "DELETE",
        )

    @patch("website.views.backend_authenticated_request")
    def test_operating_hours_crud_and_validation(self, mock_backend):
        mock_backend.return_value = (201, {"id": 9})
        res = self.client.post(
            reverse("workshop_operating_hours_add", args=[2]),
            {"weekday": "0", "opening_time": "09:00", "closing_time": "18:00"},
        )
        self.assertRedirects(
            res, reverse("workshop_dashboard") + "#workshop-management", fetch_redirect_response=False
        )
        mock_backend.assert_called_once_with(
            "workshops/branches/2/operating-hours/",
            "owner-token",
            "POST",
            {
                "weekday": 0,
                "is_closed": False,
                "opening_time": "09:00:00",
                "closing_time": "18:00:00",
            },
        )

        # Invalid closing <= opening blocked before hitting backend
        mock_backend.reset_mock()
        self.client.post(
            reverse("workshop_operating_hours_add", args=[2]),
            {"weekday": "1", "opening_time": "18:00", "closing_time": "09:00"},
        )
        mock_backend.assert_not_called()

        # Closed day edit sends nulls
        mock_backend.return_value = (200, {"id": 9})
        self.client.post(
            reverse("workshop_operating_hours_edit", args=[9]),
            {"weekday": "6", "is_closed": "on"},
        )
        mock_backend.assert_called_once_with(
            "workshops/operating-hours/9/",
            "owner-token",
            "PATCH",
            {
                "weekday": 6,
                "is_closed": True,
                "opening_time": None,
                "closing_time": None,
            },
        )

        # Delete
        mock_backend.reset_mock()
        mock_backend.return_value = (204, {})
        self.client.post(reverse("workshop_operating_hours_delete", args=[9]))
        mock_backend.assert_called_once_with(
            "workshops/operating-hours/9/",
            "owner-token",
            "DELETE",
        )

    @patch("website.views.backend_authenticated_request")
    def test_staff_invitations_edit_deactivate_and_working_hours(self, mock_backend):
        mock_backend.return_value = (201, {"acceptance_token": "abc-123"})
        res = self.client.post(
            reverse("workshop_staff_invite", args=[2]),
            {"email": "mech@example.com"},
        )
        self.assertRedirects(
            res, reverse("workshop_dashboard") + "#mechanics", fetch_redirect_response=False
        )
        mock_backend.assert_called_once_with(
            "staff/invitations/",
            "owner-token",
            "POST",
            {"branch_id": 2, "email": "mech@example.com"},
        )

        mock_backend.reset_mock()
        mock_backend.return_value = (200, {"message": "Revoked"})
        self.client.post(reverse("workshop_staff_invitation_revoke", args=[7]))
        mock_backend.assert_called_once_with(
            "staff/invitations/7/revoke/",
            "owner-token",
            "POST",
            {},
        )

        mock_backend.reset_mock()
        mock_backend.return_value = (200, {"id": 3})
        self.client.post(
            reverse("workshop_staff_edit", args=[3]),
            {"position": "SERVICE_ADVISOR", "departments": ["1", "2"]},
        )
        mock_backend.assert_called_once_with(
            "staff/3/",
            "owner-token",
            "PATCH",
            {"position": "SERVICE_ADVISOR", "departments": [1, 2]},
        )

        mock_backend.reset_mock()
        mock_backend.return_value = (200, {"message": "Deactivated"})
        self.client.post(reverse("workshop_staff_deactivate", args=[3]))
        mock_backend.assert_called_once_with(
            "staff/3/deactivate/",
            "owner-token",
            "POST",
            {},
        )

        mock_backend.reset_mock()
        mock_backend.return_value = (201, {"id": 11})
        self.client.post(
            reverse("workshop_staff_working_hours_add", args=[3]),
            {"weekday": "2", "start_time": "08:30", "end_time": "17:00"},
        )
        mock_backend.assert_called_once_with(
            "staff/3/working-hours/",
            "owner-token",
            "POST",
            {
                "weekday": 2,
                "is_day_off": False,
                "start_time": "08:30:00",
                "end_time": "17:00:00",
            },
        )

    @patch("website.views.backend_authenticated_request")
    def test_repair_job_lifecycle_actions(self, mock_backend):
        mock_backend.return_value = (201, {"id": 15})
        res = self.client.post(
            reverse("workshop_repair_create"),
            {
                "appointment_id": "20",
                "customer_concern": "Brake noise",
                "internal_notes": "Check front rotors",
                "assigned_mechanic": "3",
            },
        )
        self.assertRedirects(
            res, reverse("workshop_dashboard") + "#jobs", fetch_redirect_response=False
        )
        mock_backend.assert_called_once_with(
            "repairs/",
            "owner-token",
            "POST",
            {
                "appointment_id": 20,
                "customer_concern": "Brake noise",
                "internal_notes": "Check front rotors",
                "assigned_mechanic": 3,
            },
        )

        mock_backend.reset_mock()
        mock_backend.return_value = (200, {"id": 15, "status": "INSPECTION"})
        self.client.post(
            reverse("workshop_repair_status_update", args=[15]),
            {"status": "INSPECTION", "note": "Starting check"},
        )
        mock_backend.assert_called_once_with(
            "repairs/15/status/",
            "owner-token",
            "POST",
            {"status": "INSPECTION", "note": "Starting check"},
        )

        mock_backend.reset_mock()
        mock_backend.return_value = (201, {"inspection": {}, "approval": {}})
        self.client.post(
            reverse("workshop_repair_inspection_add", args=[15]),
            {
                "findings": "Worn brake pads",
                "recommended_work": "Replace pads",
                "estimated_cost": "4500.00",
            },
        )
        mock_backend.assert_called_once_with(
            "repairs/15/inspections/",
            "owner-token",
            "POST",
            {
                "findings": "Worn brake pads",
                "recommended_work": "Replace pads",
                "estimated_cost": "4500.00",
            },
        )

        mock_backend.reset_mock()
        mock_backend.return_value = (201, {"id": 31})
        self.client.post(
            reverse("workshop_repair_task_add", args=[15]),
            {
                "title": "Swap pads",
                "description": "Front pair",
                "estimated_minutes": "45",
                "assigned_mechanic": "3",
            },
        )
        mock_backend.assert_called_once_with(
            "repairs/15/tasks/",
            "owner-token",
            "POST",
            {
                "title": "Swap pads",
                "description": "Front pair",
                "estimated_minutes": 45,
                "assigned_mechanic": 3,
            },
        )

        mock_backend.reset_mock()
        mock_backend.return_value = (200, {"id": 31, "status": "COMPLETED"})
        self.client.post(
            reverse("workshop_repair_task_update", args=[15, 31]),
            {"status": "COMPLETED", "assigned_mechanic": "3"},
        )
        mock_backend.assert_called_once_with(
            "repairs/15/tasks/31/",
            "owner-token",
            "PATCH",
            {"status": "COMPLETED", "assigned_mechanic": 3},
        )

    @patch("website.views.backend_authenticated_request")
    def test_billing_invoice_bill_image_and_payment(self, mock_backend):
        mock_backend.return_value = (201, {"id": 40})
        res = self.client.post(
            reverse("workshop_invoice_create"),
            {
                "repair_job_id": "15",
                "discount": "500.00",
                "tax": "100.00",
                "notes": "Brake job",
                "item_type": ["LABOR", "PART"],
                "item_description": ["Labor", "Front Pads"],
                "item_quantity": ["1", "2"],
                "item_unit_price": ["1500.00", "2000.00"],
            },
        )
        self.assertRedirects(
            res, reverse("workshop_dashboard") + "#billing", fetch_redirect_response=False
        )
        mock_backend.assert_called_once_with(
            "billing/invoices/",
            "owner-token",
            "POST",
            {
                "repair_job_id": 15,
                "discount": "500.00",
                "tax": "100.00",
                "notes": "Brake job",
                "items": [
                    {
                        "item_type": "LABOR",
                        "description": "Labor",
                        "quantity": 1,
                        "unit_price": "1500.00",
                    },
                    {
                        "item_type": "PART",
                        "description": "Front Pads",
                        "quantity": 2,
                        "unit_price": "2000.00",
                    },
                ],
            },
        )

        # Reject invalid discount > subtotal
        mock_backend.reset_mock()
        self.client.post(
            reverse("workshop_invoice_create"),
            {
                "repair_job_id": "15",
                "discount": "9999.00",
                "tax": "0",
                "item_type": ["LABOR"],
                "item_description": ["Labor"],
                "item_quantity": ["1"],
                "item_unit_price": ["100.00"],
            },
        )
        mock_backend.assert_not_called()

        # Upload valid PNG bill image
        mock_backend.return_value = (200, {"detail": "Uploaded"})
        png_file = SimpleUploadedFile(
            "bill.png", b"\x89PNG\r\n\x1a\nfake", content_type="image/png"
        )
        self.client.post(
            reverse("workshop_invoice_bill_image_upload", args=[40]),
            {"bill_image": png_file},
        )
        mock_backend.assert_called_once_with(
            "billing/invoices/40/bill-image/",
            "owner-token",
            "PATCH",
            {"bill_image": ANY},
        )

        # Reject invalid bill image extension
        mock_backend.reset_mock()
        bad_file = SimpleUploadedFile("bill.txt", b"hello", content_type="text/plain")
        self.client.post(
            reverse("workshop_invoice_bill_image_upload", args=[40]),
            {"bill_image": bad_file},
        )
        mock_backend.assert_not_called()

        # Record cash payment
        mock_backend.return_value = (201, {"id": 99})
        self.client.post(
            reverse("workshop_invoice_payment_add", args=[40]),
            {"amount": "2500.00", "reference_number": "REC-1", "notes": "Cash"},
        )
        mock_backend.assert_called_once_with(
            "billing/invoices/40/payments/",
            "owner-token",
            "POST",
            {"amount": "2500.00", "reference_number": "REC-1", "notes": "Cash"},
        )

    @patch("website.views.backend_authenticated_request")
    @patch("website.views.backend_get")
    def test_chat_and_notification_delete(self, mock_get, mock_req):
        mock_get.return_value = (
            200,
            [{"id": 1, "sender": 5, "sender_name": "cust", "content": "Hi"}],
        )
        res = self.client.get(reverse("workshop_chat_messages", args=[8]))
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["success"])
        self.assertEqual(len(res.json()["messages"]), 1)

        mock_req.return_value = (201, {"id": 2, "content": "Hello!"})
        res = self.client.post(
            reverse("workshop_chat_send_message", args=[8]),
            '{"content": "Hello!"}',
            content_type="application/json",
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(res.status_code, 201)
        self.assertTrue(res.json()["success"])
        mock_req.assert_called_once_with(
            "chat/conversations/8/messages/",
            "owner-token",
            "POST",
            {"content": "Hello!"},
        )

        mock_req.reset_mock()
        mock_req.return_value = (204, {})
        res = self.client.post(reverse("workshop_notification_delete", args=[55]))
        self.assertRedirects(
            res, reverse("workshop_dashboard") + "#notifications", fetch_redirect_response=False
        )
        mock_req.assert_called_once_with(
            "notifications/55/",
            "owner-token",
            "DELETE",
        )

    @patch("website.views.backend_get")
    def test_workshop_dashboard_renders_all_sections_gracefully_with_404s(self, mock_get):
        def fake_get(endpoint, token):
            if endpoint == "workshops/":
                return (200, [{"id": 1, "name": "Apex Auto", "is_active": True}])
            if endpoint == "workshops/1/branches/":
                return (200, [{"id": 2, "name": "Main", "is_primary": True, "is_active": True}])
            if endpoint == "workshops/branches/2/services/":
                return (200, [])
            if endpoint == "workshops/branches/2/departments/":
                return (200, [])
            if endpoint == "workshops/branches/2/operating-hours/":
                return (200, [])
            return (404, {"detail": "Not found"})

        mock_get.side_effect = fake_get
        res = self.client.get(reverse("workshop_dashboard"))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Billing &amp; Invoices")
        self.assertContains(res, "Customer Chat")
        self.assertContains(res, "Roadside Assistance")
        self.assertContains(res, "Operating Hours (Weekly Schedule)")


class AdminExtendedFeaturesTests(TestCase):

    def setUp(self):
        session = self.client.session
        session["admin_authenticated"] = True
        session["admin_access_token"] = "admin-token"
        session["admin_user"] = {"id": 1, "username": "admin", "role": "ADMIN"}
        session.save()

    @patch("website.views.backend_get_binary")
    def test_admin_application_document_download(self, mock_bin):
        mock_bin.return_value = (
            200,
            b"%PDF-1.4 fake",
            "application/pdf",
            'attachment; filename="license.pdf"',
            "",
        )
        res = self.client.get(reverse("admin_workshop_application_document", args=[12]))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res["Content-Type"], "application/pdf")
        self.assertIn("license.pdf", res["Content-Disposition"])
        self.assertEqual(res.content, b"%PDF-1.4 fake")

    @patch("website.views.backend_authenticated_request")
    def test_admin_notifications_actions(self, mock_req):
        mock_req.return_value = (200, {"id": 5, "is_read": True})
        res = self.client.post(reverse("admin_notification_mark_read", args=[5]))
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["success"])

        mock_req.reset_mock()
        mock_req.return_value = (200, {"updated_count": 3})
        res = self.client.post(reverse("admin_notifications_mark_all_read"))
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["success"])

        mock_req.reset_mock()
        mock_req.return_value = (204, {})
        res = self.client.post(reverse("admin_notification_delete", args=[5]))
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["success"])


class RemovedPortalsTests(TestCase):

    def test_portal_home_and_mechanic_and_customer_routes_return_404(self):
        for removed_path in (
            "/",
            "/mechanic-login/",
            "/mechanic-invite/",
            "/mechanic-dashboard/",
            "/customer-login/",
            "/customer-register/",
            "/customer-dashboard/",
        ):
            res = self.client.get(removed_path)
            self.assertEqual(res.status_code, 404, f"Expected 404 for {removed_path}")


class AdminAnalyticsAndMechanicSkillsTests(TestCase):

    @patch("website.views.backend_get")
    def test_admin_dashboard_computes_platform_analytics_and_renders_tables(self, mock_get):
        session = self.client.session
        session["admin_authenticated"] = True
        session["admin_access_token"] = "admin-token"
        session["admin_user"] = {"id": 1, "username": "admin", "role": "ADMIN"}
        session.save()

        def fake_get(endpoint, token):
            if endpoint == "auth/profile/":
                return (200, {"id": 1, "username": "admin", "email": "admin@example.com", "role": "ADMIN"})
            if endpoint == "appointments/":
                return (200, [{"id": 10, "customer_name": "Bilal", "workshop_name": "Apex", "branch_name": "Main", "service_name": "Oil Change", "status": "COMPLETED"}])
            if endpoint == "repairs/":
                return (200, [{"id": 20, "job_number": "JOB-20", "vehicle_name": "2022 Toyota Corolla", "branch_name": "Main", "status": "COMPLETED"}])
            if endpoint == "billing/invoices/":
                return (200, [{"id": 30, "invoice_number": "INV-30", "customer_name": "Bilal", "total_amount": "5000.00", "amount_paid": "3500.00", "balance_due": "1500.00", "status": "PARTIALLY_PAID"}])
            if endpoint == "staff/":
                return (200, [{"id": 40, "username": "mech1"}])
            if endpoint == "notifications/unread-count/":
                return (200, {"unread_count": 2})
            return (200, [])

        mock_get.side_effect = fake_get
        res = self.client.get(reverse("admin_dashboard"))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "3500.00")
        self.assertContains(res, "1500.00")
        self.assertContains(res, "JOB-20")
        self.assertContains(res, "INV-30")
        self.assertContains(res, "Oil Change")

    @patch("website.views.backend_get")
    def test_workshop_dashboard_displays_mechanic_skills_and_bio(self, mock_get):
        session = self.client.session
        session["website_authenticated"] = True
        session["website_access_token"] = "owner-token"
        session["website_user"] = {"id": 10, "username": "owner1", "role": "WORKSHOP_OWNER"}
        session.save()

        def fake_get(endpoint, token):
            if endpoint == "workshops/":
                return (200, [{"id": 1, "name": "Apex Auto", "is_active": True}])
            if endpoint == "workshops/1/branches/":
                return (200, [{"id": 2, "name": "Main", "is_primary": True, "is_active": True}])
            if endpoint == "staff/skills/":
                return (200, [{"id": 1, "name": "Engine Diagnostics"}, {"id": 2, "name": "Brake Repair"}])
            if endpoint == "staff/?branch=2":
                return (200, [{
                    "id": 7,
                    "username": "ustad_ali",
                    "branch": 2,
                    "position": "MECHANIC",
                    "is_active": True,
                    "mechanic_profile": {
                        "skills": [1, 2],
                        "bio": "10 years hybrid and EFI specialist",
                        "experience_years": 10,
                        "is_available": True,
                    },
                }])
            if endpoint == "notifications/unread-count/":
                return (200, {"unread_count": 0})
            return (200, [])

        mock_get.side_effect = fake_get
        res = self.client.get(reverse("workshop_dashboard"))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Engine Diagnostics, Brake Repair")
        self.assertContains(res, "10 years hybrid and EFI specialist")


class DocumentViewerUserStatusSuspensionAndLiveSyncTests(TestCase):

    def _login_admin(self):
        session = self.client.session
        session["admin_authenticated"] = True
        session["admin_access_token"] = "admin-token"
        session["admin_user"] = {"id": 1, "username": "admin", "role": "ADMIN"}
        session.save()

    def _login_owner(self):
        session = self.client.session
        session["website_authenticated"] = True
        session["website_access_token"] = "owner-token"
        session["website_user"] = {"id": 10, "username": "owner1", "role": "WORKSHOP_OWNER"}
        session.save()

    @patch("website.views.backend_get_binary")
    @patch("website.views.backend_authenticated_request")
    @patch("website.views.backend_post")
    def test_uploaded_workshop_document_is_viewable_inline_by_admin_even_on_local_backend(
        self, mock_post, mock_req, mock_bin
    ):
        with tempfile.TemporaryDirectory() as tmpdir:
            with override_settings(APPLICATION_DOCUMENTS_DIR=tmpdir):
                mock_post.side_effect = [
                    (201, {"id": 88}),
                    (200, {"token": "new-tok", "user": {"id": 88, "username": "newowner", "role": "CUSTOMER"}}),
                ]
                mock_req.return_value = (201, {"id": 77, "status": "PENDING"})

                img_file = SimpleUploadedFile(
                    "billbook.png", b"\x89PNG\r\n\x1a\nfake-image-bytes", content_type="image/png"
                )
                reg_res = self.client.post(
                    reverse("workshop_owner_register"),
                    {
                        "username": "newowner",
                        "email": "newowner@example.com",
                        "first_name": "New",
                        "last_name": "Owner",
                        "password": "StrongPassword123",
                        "password_confirm": "StrongPassword123",
                        "business_name": "Star Auto",
                        "business_email": "star@example.com",
                        "business_phone": "03001234567",
                        "business_address": "Main St",
                        "city": "Lahore",
                        "description": "Full service",
                        "business_document": img_file,
                    },
                )
                self.assertEqual(reg_res.status_code, 200)
                self.assertContains(reg_res, "submitted successfully")

                # Admin views the document inline even when local backend returns 404.
                self._login_admin()
                mock_bin.return_value = (404, b"", "", "", "Not found")
                doc_res = self.client.get(
                    reverse("admin_workshop_application_document", args=[77]) + "?mode=inline"
                )
                self.assertEqual(doc_res.status_code, 200)
                self.assertEqual(doc_res["Content-Type"], "image/png")
                self.assertIn("inline", doc_res["Content-Disposition"])
                self.assertEqual(doc_res["X-Frame-Options"], "SAMEORIGIN")
                self.assertEqual(doc_res.content, b"\x89PNG\r\n\x1a\nfake-image-bytes")

    @patch("website.views.backend_post")
    def test_workshop_registration_rejects_invalid_document_extension(self, mock_post):
        bad_file = SimpleUploadedFile("virus.exe", b"MZ...", content_type="application/octet-stream")
        res = self.client.post(
            reverse("workshop_owner_register"),
            {
                "username": "badowner",
                "email": "bad@example.com",
                "first_name": "Bad",
                "last_name": "Owner",
                "password": "StrongPassword123",
                "password_confirm": "StrongPassword123",
                "business_name": "Bad Auto",
                "business_email": "bad@auto.com",
                "business_phone": "03001234567",
                "business_address": "Main St",
                "city": "Lahore",
                "description": "",
                "business_document": bad_file,
            },
        )
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "JPG, JPEG, PNG, WEBP, or PDF")
        mock_post.assert_not_called()

    @patch("website.views.backend_get")
    def test_user_management_shows_rejected_application_status_instead_of_active(self, mock_get):
        self._login_admin()

        def fake_get(endpoint, token):
            if endpoint == "auth/profile/":
                return (200, {"id": 1, "username": "admin", "email": "admin@example.com", "role": "ADMIN"})
            if endpoint == "workshops/admin/applications/":
                return (200, [
                    {"id": 5, "applicant_username": "rejected_user", "business_name": "Fake Auto", "status": "REJECTED", "admin_note": "Blurry document"},
                    {"id": 6, "applicant_username": "pending_user", "business_name": "New Auto", "status": "PENDING", "admin_note": ""},
                ])
            if endpoint == "auth/admin/users/":
                return (200, [
                    {"id": 2, "username": "rejected_user", "email": "r@e.com", "first_name": "Rej", "last_name": "User", "role": "CUSTOMER", "is_active": True},
                    {"id": 3, "username": "pending_user", "email": "p@e.com", "first_name": "Pen", "last_name": "User", "role": "CUSTOMER", "is_active": True},
                    {"id": 4, "username": "susp_owner", "email": "s@e.com", "first_name": "Susp", "last_name": "Owner", "role": "WORKSHOP_OWNER", "is_active": True},
                ])
            if endpoint == "workshops/admin/moderation/workshops/":
                return (200, [{"id": 9, "name": "Susp Auto", "owner": "susp_owner", "is_suspended": True}])
            if endpoint == "notifications/unread-count/":
                return (200, {"unread_count": 0})
            return (200, [])

        mock_get.side_effect = fake_get
        res = self.client.get(reverse("admin_dashboard"))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Application Rejected")
        self.assertContains(res, "Blurry document")
        self.assertContains(res, "Pending Approval")
        self.assertContains(res, "Workshop Suspended")

    @patch("website.views.backend_authenticated_request")
    def test_suspension_blocks_both_timed_and_indefinite_selected_simultaneously(self, mock_req):
        self._login_admin()

        # Selecting BOTH indefinite=true AND duration/unit must be rejected with 400.
        res = self.client.post(
            reverse("admin_workshop_moderation_action", args=[5, "suspend"]),
            '{"reason": "Violation", "indefinite": true, "duration": 2, "unit": "hours"}',
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 400)
        self.assertFalse(res.json()["success"])
        self.assertIn("both cannot be selected", res.json()["message"])
        mock_req.assert_not_called()

        # Indefinite alone succeeds cleanly.
        mock_req.return_value = (200, {"message": "Suspended"})
        res = self.client.post(
            reverse("admin_workshop_moderation_action", args=[5, "suspend"]),
            '{"reason": "Violation", "indefinite": true}',
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 200)
        mock_req.assert_called_once_with(
            "workshops/admin/moderation/workshops/5/suspend/",
            "admin-token",
            "POST",
            {"reason": "Violation", "indefinite": True},
        )

        # Timed suspension with invalid duration rejected.
        mock_req.reset_mock()
        res = self.client.post(
            reverse("admin_workshop_moderation_action", args=[5, "suspend"]),
            '{"reason": "Violation", "indefinite": false, "duration": 0, "unit": "hours"}',
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 400)
        mock_req.assert_not_called()

        # Timed suspension with valid duration & unit succeeds.
        res = self.client.post(
            reverse("admin_workshop_moderation_action", args=[5, "suspend"]),
            '{"reason": "Violation", "indefinite": false, "duration": 3, "unit": "days"}',
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 200)
        mock_req.assert_called_once_with(
            "workshops/admin/moderation/workshops/5/suspend/",
            "admin-token",
            "POST",
            {"reason": "Violation", "indefinite": False, "duration": 3, "unit": "days"},
        )

    @patch("website.views.backend_post")
    def test_admin_and_workshop_owner_sessions_do_not_overwrite_each_other(self, mock_post):
        # Owner logs in first.
        mock_post.return_value = (
            200,
            {"token": "owner-tok", "user": {"id": 10, "username": "owner1", "email": "o@e.com", "role": "WORKSHOP_OWNER"}},
        )
        self.client.post(reverse("workshop_owner_login"), {"username": "owner1", "password": "StrongPassword123"})
        self.assertTrue(self.client.session.get("website_authenticated"))

        # Admin logs in on the same browser — owner session must remain intact!
        mock_post.return_value = (
            200,
            {"token": "admin-tok", "user": {"id": 1, "username": "admin", "email": "a@e.com", "role": "ADMIN"}},
        )
        self.client.post(reverse("admin_login"), {"username": "admin", "password": "StrongPassword123"})
        self.assertTrue(self.client.session.get("admin_authenticated"))
        self.assertTrue(self.client.session.get("website_authenticated"))

        # Admin logs out — owner session must STILL remain intact!
        self.client.post(reverse("admin_logout"))
        self.assertNotIn("admin_authenticated", self.client.session)
        self.assertTrue(self.client.session.get("website_authenticated"))

    @patch("website.views.backend_get")
    def test_live_status_endpoints_return_fresh_admin_and_workshop_state(self, mock_get):
        self._login_admin()
        self._login_owner()

        def fake_get(endpoint, token):
            if endpoint == "auth/profile/":
                return (200, {"id": 1, "username": "admin", "role": "ADMIN"})
            if endpoint == "workshops/owner/suspension-status/":
                return (200, [{"id": 5, "name": "Apex", "is_suspended": True, "reason": "Audit", "indefinite": True}])
            if endpoint == "workshops/":
                return (200, [{"id": 5, "name": "Apex", "is_active": True}])
            if endpoint == "notifications/unread-count/":
                return (200, {"unread_count": 3})
            return (200, [])

        mock_get.side_effect = fake_get

        admin_res = self.client.get(reverse("admin_live_status"))
        self.assertEqual(admin_res.status_code, 200)
        self.assertTrue(admin_res.json()["success"])
        self.assertEqual(admin_res.json()["unread_notification_count"], 3)

        owner_res = self.client.get(reverse("workshop_live_status"))
        self.assertEqual(owner_res.status_code, 200)
        owner_json = owner_res.json()
        self.assertTrue(owner_json["success"])
        self.assertTrue(owner_json["suspension_status"]["is_suspended"])
        self.assertEqual(owner_json["unread_notification_count"], 3)
        self.assertTrue(owner_json["fingerprint"])



