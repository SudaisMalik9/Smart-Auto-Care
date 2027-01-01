import re
from datetime import timedelta

from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from accounts.models import PasswordResetOTP, User


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    EMAIL_NOTIFICATIONS_ENABLED=True,
    PASSWORD_RESET_OTP_COOLDOWN_SECONDS=60,
    PASSWORD_RESET_OTP_EXPIRY_MINUTES=10,
    PASSWORD_RESET_OTP_MAX_ATTEMPTS=3,
)
class PasswordResetOTPSecurityTests(APITestCase):
    def setUp(self):
        cache.clear()
        mail.outbox.clear()
        self.user = User.objects.create_user(
            username="otp_user",
            email="otp_user@example.com",
            password="OldPassword123!",
            role="CUSTOMER",
        )
        self.existing_token = Token.objects.create(user=self.user)

    def _extract_otp_from_email(self, index=-1):
        body = mail.outbox[index].body
        match = re.search(r"\b(\d{6})\b", body)
        self.assertIsNotNone(match, msg=f"No 6-digit OTP found in email: {body}")
        return match.group(1)

    def test_request_otp_prevents_user_enumeration_and_stores_hash_only(self):
        with self.captureOnCommitCallbacks(execute=True):
            res_real = self.client.post(
                "/api/auth/password-reset/request-otp/",
                {"email": self.user.email},
                format="json",
            )
            res_fake = self.client.post(
                "/api/auth/password-reset/request-otp/",
                {"email": "nonexistent@example.com"},
                format="json",
            )

        self.assertEqual(res_real.status_code, status.HTTP_200_OK)
        self.assertEqual(res_fake.status_code, status.HTTP_200_OK)
        self.assertEqual(res_real.data, res_fake.data)

        self.assertEqual(len(mail.outbox), 1)
        otp_code = self._extract_otp_from_email()
        # OTP must never be exposed in API response or stored plaintext in DB
        self.assertNotIn(otp_code, str(res_real.data))
        record = PasswordResetOTP.objects.get(user=self.user)
        self.assertNotEqual(record.otp_hash, otp_code)
        self.assertTrue(record.check_otp(otp_code))

    def test_full_otp_verify_and_password_reset_invalidates_tokens_and_replay(self):
        with self.captureOnCommitCallbacks(execute=True):
            req = self.client.post(
                "/api/auth/password-reset/request-otp/",
                {"email": self.user.email},
                format="json",
            )
        self.assertEqual(req.status_code, status.HTTP_200_OK)
        otp_code = self._extract_otp_from_email()

        verify = self.client.post(
            "/api/auth/password-reset/verify-otp/",
            {"email": self.user.email, "otp": otp_code},
            format="json",
        )
        self.assertEqual(verify.status_code, status.HTTP_200_OK)
        reset_token = verify.data["reset_token"]

        confirm = self.client.post(
            "/api/auth/password-reset/confirm/",
            {
                "email": self.user.email,
                "reset_token": reset_token,
                "new_password": "NewStrongPassword456!",
                "new_password_confirm": "NewStrongPassword456!",
            },
            format="json",
        )
        self.assertEqual(confirm.status_code, status.HTTP_200_OK)

        # Existing token invalidated
        self.assertFalse(Token.objects.filter(key=self.existing_token.key).exists())

        # Old password rejected, new password works
        old_login = self.client.post(
            "/api/auth/login/",
            {"email": self.user.email, "password": "OldPassword123!"},
            format="json",
        )
        self.assertEqual(old_login.status_code, status.HTTP_400_BAD_REQUEST)

        new_login = self.client.post(
            "/api/auth/login/",
            {"email": self.user.email, "password": "NewStrongPassword456!"},
            format="json",
        )
        self.assertEqual(new_login.status_code, status.HTTP_200_OK)

        # Single-use replay rejected
        replay = self.client.post(
            "/api/auth/password-reset/confirm/",
            {
                "email": self.user.email,
                "reset_token": reset_token,
                "new_password": "AnotherPassword789!",
                "new_password_confirm": "AnotherPassword789!",
            },
            format="json",
        )
        self.assertEqual(replay.status_code, status.HTTP_400_BAD_REQUEST)

    def test_resend_cooldown_and_previous_otp_invalidation(self):
        with self.captureOnCommitCallbacks(execute=True):
            r1 = self.client.post(
                "/api/auth/password-reset/request-otp/",
                {"email": self.user.email},
                format="json",
            )
        self.assertEqual(r1.status_code, status.HTTP_200_OK)
        first_otp = self._extract_otp_from_email(0)

        # Immediate resend blocked by cooldown (429)
        r_blocked = self.client.post(
            "/api/auth/password-reset/request-otp/",
            {"email": self.user.email},
            format="json",
        )
        self.assertEqual(r_blocked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

        # Clear cooldown, reissue OTP -> old OTP becomes invalid
        cache.clear()
        with self.captureOnCommitCallbacks(execute=True):
            r2 = self.client.post(
                "/api/auth/password-reset/request-otp/",
                {"email": self.user.email},
                format="json",
            )
        self.assertEqual(r2.status_code, status.HTTP_200_OK)
        second_otp = self._extract_otp_from_email(-1)

        if first_otp != second_otp:
            old_verify = self.client.post(
                "/api/auth/password-reset/verify-otp/",
                {"email": self.user.email, "otp": first_otp},
                format="json",
            )
            self.assertEqual(old_verify.status_code, status.HTTP_400_BAD_REQUEST)

    def test_expired_otp_and_max_attempts_lockout(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(
                "/api/auth/password-reset/request-otp/",
                {"email": self.user.email},
                format="json",
            )
        real_otp = self._extract_otp_from_email()
        wrong_otp = "000000" if real_otp != "000000" else "999999"

        # 3 failed attempts lock out OTP
        for _ in range(3):
            res = self.client.post(
                "/api/auth/password-reset/verify-otp/",
                {"email": self.user.email, "otp": wrong_otp},
                format="json",
            )
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        # Even real OTP is now rejected because max_attempts was reached
        locked = self.client.post(
            "/api/auth/password-reset/verify-otp/",
            {"email": self.user.email, "otp": real_otp},
            format="json",
        )
        self.assertEqual(locked.status_code, status.HTTP_400_BAD_REQUEST)

        # Fresh expired OTP also rejected
        cache.clear()
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(
                "/api/auth/password-reset/request-otp/",
                {"email": self.user.email},
                format="json",
            )
        fresh_otp = self._extract_otp_from_email(-1)
        latest = PasswordResetOTP.objects.filter(user=self.user).latest("created_at")
        latest.expires_at = timezone.now() - timedelta(minutes=1)
        latest.save(update_fields=["expires_at"])

        exp_res = self.client.post(
            "/api/auth/password-reset/verify-otp/",
            {"email": self.user.email, "otp": fresh_otp},
            format="json",
        )
        self.assertEqual(exp_res.status_code, status.HTTP_400_BAD_REQUEST)
