
import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.utils import timezone

class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, username, email, password=None, **extra_fields):
        if not username:
            raise ValueError("A username is required.")

        if not email:
            raise ValueError("An email address is required.")

        email = self.normalize_email(email)

        user = self.model(
            username=username,
            email=email,
            **extra_fields,
        )
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, username, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        extra_fields["role"] = User.Role.ADMIN

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")

        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self.create_user(username, email, password, **extra_fields)


class User(AbstractUser):

    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Admin"
        WORKSHOP_OWNER = "WORKSHOP_OWNER", "Workshop Owner"
        BRANCH_MANAGER = "BRANCH_MANAGER", "Branch Manager"
        CUSTOMER = "CUSTOMER", "Customer"
        MECHANIC = "MECHANIC", "Mechanic"

    email = models.EmailField(unique=True)

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.CUSTOMER,
    )

    objects = UserManager()

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"

def website_pairing_expiry():
    return timezone.now() + timedelta(minutes=5)


class WebsitePairingCode(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="website_pairing_codes",
        null=True,
        blank=True,
    )

    code_hash = models.CharField(max_length=64, unique=True)

    created_at = models.DateTimeField(auto_now_add=True)

    expires_at = models.DateTimeField(
        default=website_pairing_expiry,
    )

    scanned_at = models.DateTimeField(null=True, blank=True)

    approved_at = models.DateTimeField(null=True, blank=True)

    rejected_at = models.DateTimeField(null=True, blank=True)

    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["expires_at", "used_at"],
                name="website_pairing_exp_idx",
            ),
        ]

    def __str__(self):
        return f"Website pairing for {self.user or 'Pending'}"


def password_reset_otp_expiry():
    minutes = int(getattr(settings, "PASSWORD_RESET_OTP_EXPIRY_MINUTES", 10) or 10)
    return timezone.now() + timedelta(minutes=minutes)


class PasswordResetOTP(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="password_reset_otps",
    )
    salt = models.CharField(max_length=32)
    otp_hash = models.CharField(max_length=64)
    reset_token_hash = models.CharField(max_length=64, blank=True, default="")
    attempts = models.PositiveSmallIntegerField(default=0)
    max_attempts = models.PositiveSmallIntegerField(default=5)
    expires_at = models.DateTimeField(default=password_reset_otp_expiry)
    verified_at = models.DateTimeField(null=True, blank=True)
    used_at = models.DateTimeField(null=True, blank=True)
    invalidated_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["user", "expires_at", "used_at"],
                name="pwd_reset_otp_user_exp_idx",
            ),
        ]

    @staticmethod
    def _hash_value(salt, value):
        key = str(settings.SECRET_KEY).encode("utf-8")
        msg = f"{salt}:{value}".encode("utf-8")
        return hmac.new(key, msg, hashlib.sha256).hexdigest()

    def set_otp(self, raw_otp):
        self.salt = secrets.token_hex(16)
        self.otp_hash = self._hash_value(self.salt, str(raw_otp))

    def check_otp(self, raw_otp):
        if not self.salt or not self.otp_hash:
            return False
        expected = self._hash_value(self.salt, str(raw_otp))
        return hmac.compare_digest(self.otp_hash, expected)

    def issue_reset_token(self):
        raw_token = secrets.token_urlsafe(32)
        self.reset_token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        return raw_token

    def check_reset_token(self, raw_token):
        if not self.reset_token_hash or not raw_token:
            return False
        candidate = hashlib.sha256(str(raw_token).encode("utf-8")).hexdigest()
        return hmac.compare_digest(self.reset_token_hash, candidate)

    @property
    def is_expired(self):
        return timezone.now() >= self.expires_at

    @property
    def is_usable(self):
        return (
            self.used_at is None
            and self.invalidated_at is None
            and not self.is_expired
            and self.attempts < self.max_attempts
        )

    def __str__(self):
        return f"PasswordResetOTP(user_id={self.user_id}, active={self.is_usable})"
