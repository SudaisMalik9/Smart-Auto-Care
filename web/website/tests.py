
import base64
from unittest.mock import patch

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

        mock_backend.return_value = (
            200,
            {
                "id": 1,
                "username": "admin",
                "email": "admin@example.com",
                "role": "ADMIN",
            },
        )

        response = self.client.get(reverse("admin_dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Admin Dashboard")
        self.assertContains(response, "Development Preview")

        mock_backend.assert_called_once_with(
            "auth/profile/",
            "admin-test-token",
        )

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


@override_settings(DEBUG=True)
class WorkshopDevelopmentLoginTests(TestCase):

    def test_development_login_page_loads(self):
        response = self.client.get(
            reverse("workshop_dev_login")
        )

        self.assertEqual(response.status_code, 200)

    def test_valid_development_credentials_create_session(self):
        response = self.client.post(
            reverse("workshop_dev_login"),
            {
                "username": "workshop_demo",
                "password": "Demo@12345",
            },
        )

        self.assertRedirects(
            response,
            reverse("workshop_dashboard"),
            fetch_redirect_response=False,
        )

        session = self.client.session

        self.assertTrue(session["website_authenticated"])
        self.assertTrue(session["website_dev_mode"])
        self.assertEqual(
            session["website_user"]["role"],
            "WORKSHOP_OWNER",
        )
        self.assertNotIn("website_access_token", session)

    def test_invalid_development_credentials_are_rejected(self):
        response = self.client.post(
            reverse("workshop_dev_login"),
            {
                "username": "wrong_user",
                "password": "wrong_password",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn(
            "website_authenticated",
            self.client.session,
        )

    @patch("website.views.backend_get")
    def test_development_dashboard_does_not_call_backend(
        self,
        mock_backend,
    ):
        session = self.client.session
        session["website_authenticated"] = True
        session["website_dev_mode"] = True
        session["website_user"] = {
            "username": "workshop_demo",
            "role": "WORKSHOP_OWNER",
        }
        session.save()

        response = self.client.get(
            reverse("workshop_dashboard")
        )

        self.assertEqual(response.status_code, 200)
        mock_backend.assert_not_called()

    @override_settings(DEBUG=False)
    def test_development_login_is_blocked_when_debug_is_false(self):
        response = self.client.get(
            reverse("workshop_dev_login")
        )

        self.assertRedirects(
            response,
            reverse("qr_pairing"),
        )

    def test_development_logout_clears_session(self):
        session = self.client.session
        session["website_authenticated"] = True
        session["website_dev_mode"] = True
        session["website_user"] = {
            "username": "workshop_demo",
            "role": "WORKSHOP_OWNER",
        }
        session.save()

        response = self.client.post(
            reverse("website_logout")
        )

        self.assertRedirects(
            response,
            reverse("workshop_dev_login"),
        )
        self.assertEqual(dict(self.client.session), {})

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

    @override_settings(DEBUG=True)
    @patch("website.views.backend_authenticated_request")
    def test_development_login_cannot_modify_services(self, mock_backend):
        session = self.client.session
        session["website_dev_mode"] = True
        session.pop("website_access_token", None)
        session.save()

        response = self.client.post(
            reverse("workshop_service_add", args=[5]),
            self.valid_payload,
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

    @override_settings(DEBUG=True)
    @patch("website.views.backend_authenticated_request")
    def test_development_login_cannot_modify_profile(
        self,
        mock_backend,
    ):
        session = self.client.session
        session["website_dev_mode"] = True
        session.pop("website_access_token", None)
        session.save()

        response = self.client.post(
            reverse("workshop_profile_edit", args=[5]),
            self.valid_payload,
        )

        self.assertRedirects(
            response,
            reverse("workshop_dashboard") + "#workshop-profile",
            fetch_redirect_response=False,
        )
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

    @override_settings(DEBUG=True)
    @patch("website.views.backend_authenticated_request")
    def test_development_login_cannot_modify_branches(
        self,
        mock_backend,
    ):
        session = self.client.session
        session["website_dev_mode"] = True
        session.pop("website_access_token", None)
        session.save()

        response = self.client.post(
            reverse("workshop_branch_add", args=[5]),
            self.valid_payload,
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
