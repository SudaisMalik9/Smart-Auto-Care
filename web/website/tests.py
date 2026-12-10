
import base64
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
        self.assertContains(response, "Scan to Login")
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
            (
                200,
                [],
            ),
            (
                200,
                [],
            ),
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

        self.assertEqual(mock_backend.call_count, 3)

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
