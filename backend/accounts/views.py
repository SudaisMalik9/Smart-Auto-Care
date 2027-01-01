
import hashlib
import secrets

from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from rest_framework import generics, status
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from notifications.email import (
    schedule_email_task,
    send_password_reset_otp_email,
)

from .models import PasswordResetOTP, User, WebsitePairingCode
from .permissions import IsAdmin, IsWorkshopOwner
from .serializers import (
    RegistrationSerializer,
    LoginSerializer,
    UserProfileSerializer,
    AdminUserSerializer,
    PasswordResetRequestSerializer,
    PasswordResetVerifyOTPSerializer,
    PasswordResetConfirmSerializer,
)


def has_active_workshop_access(user):
    """Check that the user owns an active workshop with an active branch."""
    return user.workshops.filter(
        is_active=True,
        branches__is_active=True,
    ).exists()


class RegisterView(generics.CreateAPIView):
    serializer_class = RegistrationSerializer
    permission_classes = [AllowAny]


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "login"

    def post(self, request):
        serializer = LoginSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)

        user = serializer.validated_data["user"]
        token, created = Token.objects.get_or_create(user=user)

        return Response(
            {
                "message": "Login successful.",
                "token": token.key,
                "user": UserProfileSerializer(user).data,
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        from notifications.models import DeviceToken

        raw_device_token = (request.data.get("device_token") or "").strip()
        with transaction.atomic():
            Token.objects.filter(user=request.user).delete()
            token_qs = DeviceToken.objects.filter(
                user=request.user,
                is_active=True,
            )
            if raw_device_token:
                token_qs = token_qs.filter(token=raw_device_token)
            token_qs.update(is_active=False, updated_at=timezone.now())

        return Response(
            {"message": "Logout successful."},
            status=status.HTTP_200_OK,
        )


class ProfileView(generics.RetrieveAPIView):
    serializer_class = UserProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user


class AdminUserListView(generics.ListAPIView):
    serializer_class = AdminUserSerializer
    permission_classes = [IsAdmin]

    def get_queryset(self):
        queryset = User.objects.all().order_by("-date_joined", "id")

        role = (self.request.query_params.get("role") or "").strip().upper()
        if role:
            queryset = queryset.filter(role=role)

        is_active = (self.request.query_params.get("is_active") or "").strip().lower()
        if is_active in ("true", "1"):
            queryset = queryset.filter(is_active=True)
        elif is_active in ("false", "0"):
            queryset = queryset.filter(is_active=False)

        search = (self.request.query_params.get("search") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(username__icontains=search)
                | Q(email__icontains=search)
                | Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
            )

        return queryset


class WebsitePairingGenerateView(APIView):
    # Website is logged out when generating a QR code.
    permission_classes = [AllowAny]
    throttle_scope = "qr_generate"

    def post(self, request):
        raw_code = secrets.token_urlsafe(32)
        code_hash = hashlib.sha256(raw_code.encode()).hexdigest()

        # Pairing starts without an assigned user.
        # The authenticated Flutter user is assigned during scanning.
        pairing = WebsitePairingCode.objects.create(
            user=None,
            code_hash=code_hash,
        )

        return Response(
            {
                "message": "QR pairing generated.",
                "code": raw_code,
                "expires_in_seconds": 300,
                "expires_at": pairing.expires_at,
            },
            status=status.HTTP_201_CREATED,
        )


class WebsitePairingScanView(APIView):
    permission_classes = [IsWorkshopOwner]
    throttle_scope = "qr_scan"

    def post(self, request):
        raw_code = request.data.get("code")

        if not isinstance(raw_code, str) or not raw_code.strip():
            return Response(
                {"detail": "Valid QR code required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not has_active_workshop_access(request.user):
            return Response(
                {"detail": "An active workshop and branch are required."},
                status=status.HTTP_403_FORBIDDEN,
            )

        code_hash = hashlib.sha256(
            raw_code.strip().encode()
        ).hexdigest()

        with transaction.atomic():
            pairing = (
                WebsitePairingCode.objects
                .select_for_update()
                .filter(code_hash=code_hash)
                .first()
            )

            if pairing is None:
                return Response(
                    {"detail": "Invalid QR code."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            if pairing.used_at or pairing.rejected_at:
                return Response(
                    {"detail": "This QR request is no longer available."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if pairing.expires_at <= timezone.now():
                return Response(
                    {"detail": "QR code expired."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if pairing.user and pairing.user_id != request.user.id:
                return Response(
                    {"detail": "This QR code is already being used."},
                    status=status.HTTP_409_CONFLICT,
                )

            # Assign the authenticated Workshop Owner at scan time.
            pairing.user = request.user

            if pairing.scanned_at is None:
                pairing.scanned_at = timezone.now()

            pairing.save(update_fields=["user", "scanned_at"])

            workshop_names = list(
                request.user.workshops.filter(
                    is_active=True,
                    branches__is_active=True,
                ).distinct().values_list("name", flat=True)
            )

            return Response({
                "message": "QR scanned. Owner approval is required.",
                "workshop_owner": request.user.username,
                "workshops": workshop_names,
                "requires_approval": True,
            })


class WebsitePairingApproveView(APIView):
    permission_classes = [IsWorkshopOwner]
    throttle_scope = "qr_approve"

    def post(self, request):
        raw_code = request.data.get("code")
        approved = request.data.get("approved")

        if not isinstance(raw_code, str) or not raw_code.strip():
            return Response(
                {"detail": "Valid QR code required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not isinstance(approved, bool):
            return Response(
                {"detail": "Approval must be true or false."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not has_active_workshop_access(request.user):
            return Response(
                {"detail": "An active workshop and branch are required."},
                status=status.HTTP_403_FORBIDDEN,
            )

        code_hash = hashlib.sha256(
            raw_code.strip().encode()
        ).hexdigest()

        with transaction.atomic():
            pairing = (
                WebsitePairingCode.objects
                .select_for_update()
                .filter(code_hash=code_hash)
                .first()
            )

            if pairing is None:
                return Response(
                    {"detail": "Invalid QR code."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            if pairing.user_id != request.user.id:
                return Response(
                    {"detail": "You cannot approve this QR request."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            if pairing.used_at or pairing.approved_at or pairing.rejected_at:
                return Response(
                    {"detail": "This request has already been handled."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if pairing.expires_at <= timezone.now():
                return Response(
                    {"detail": "QR code expired."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if pairing.scanned_at is None:
                return Response(
                    {"detail": "Scan the QR code first."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if approved:
                pairing.approved_at = timezone.now()
            else:
                pairing.rejected_at = timezone.now()

            pairing.save(
                update_fields=["approved_at", "rejected_at"]
            )

        return Response({
            "message": (
                "Website login approved."
                if approved
                else "Website login rejected."
            ),
            "approved": approved,
        })


class WebsitePairingExchangeView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "qr_exchange"

    def post(self, request):
        raw_code = request.data.get("code")

        if not isinstance(raw_code, str) or not raw_code.strip():
            return Response(
                {"detail": "A valid pairing code is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        code_hash = hashlib.sha256(
            raw_code.strip().encode()
        ).hexdigest()

        with transaction.atomic():
            pairing = (
                WebsitePairingCode.objects
                .select_for_update(of=("self",))
                .select_related("user")
                .filter(code_hash=code_hash)
                .first()
            )

            if pairing is None:
                return Response(
                    {"detail": "Invalid pairing code."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if pairing.used_at:
                return Response(
                    {"detail": "This pairing code has already been used."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if pairing.expires_at <= timezone.now():
                return Response(
                    {"detail": "This pairing code has expired."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if pairing.rejected_at:
                return Response(
                    {"detail": "The Workshop Owner rejected this login."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            if not pairing.approved_at:
                return Response(
                    {
                        "status": "pending",
                        "message": "Waiting for Workshop Owner approval.",
                    },
                    status=status.HTTP_202_ACCEPTED,
                )

            user = pairing.user

            if (
                user is None
                or not user.is_active
                or user.role != "WORKSHOP_OWNER"
                or not has_active_workshop_access(user)
            ):
                return Response(
                    {"detail": "This account cannot access the website."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            # Mark the pairing as used before returning the token.
            pairing.used_at = timezone.now()
            pairing.save(update_fields=["used_at"])

            token, created = Token.objects.get_or_create(user=user)

            return Response({
                "message": "Website login successful.",
                "token": token.key,
                "user": UserProfileSerializer(user).data,
            })


def _otp_cooldown_cache_key(normalized_email):
    digest = hashlib.sha256(normalized_email.encode("utf-8")).hexdigest()
    return f"pwd_reset_otp_cooldown:{digest}"


class PasswordResetRequestOTPView(APIView):
    """
    Request a 6-digit email OTP to reset a forgotten password.
    Always returns a generic response to prevent user enumeration.
    """

    permission_classes = [AllowAny]
    throttle_scope = "password_reset_request"

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]

        cooldown_seconds = int(
            getattr(settings, "PASSWORD_RESET_OTP_COOLDOWN_SECONDS", 60) or 60
        )
        expiry_minutes = int(
            getattr(settings, "PASSWORD_RESET_OTP_EXPIRY_MINUTES", 10) or 10
        )
        max_attempts = int(
            getattr(settings, "PASSWORD_RESET_OTP_MAX_ATTEMPTS", 5) or 5
        )

        # Apply resend cooldown uniformly across existing & non-existing emails
        # to avoid leaking account existence.
        cooldown_key = _otp_cooldown_cache_key(email)
        now = timezone.now()
        cooldown_until_ts = cache.get(cooldown_key)
        if cooldown_until_ts is not None and now.timestamp() < float(cooldown_until_ts):
            retry_after = max(1, int(float(cooldown_until_ts) - now.timestamp()))
            return Response(
                {
                    "detail": (
                        "Please wait before requesting another verification code."
                    ),
                    "retry_after_seconds": retry_after,
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        if cooldown_seconds > 0:
            cache.set(
                cooldown_key,
                (now + timedelta(seconds=cooldown_seconds)).timestamp(),
                timeout=cooldown_seconds,
            )

        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if user is not None:
            raw_otp = f"{secrets.randbelow(1_000_000):06d}"
            with transaction.atomic():
                PasswordResetOTP.objects.filter(
                    user=user,
                    used_at__isnull=True,
                    invalidated_at__isnull=True,
                ).update(invalidated_at=now)

                otp_record = PasswordResetOTP(
                    user=user,
                    max_attempts=max_attempts,
                    expires_at=now + timedelta(minutes=expiry_minutes),
                )
                otp_record.set_otp(raw_otp)
                otp_record.save()

                recipient_email = user.email
                display_name = user.get_full_name().strip() or user.username
                transaction.on_commit(
                    lambda: schedule_email_task(
                        send_password_reset_otp_email,
                        recipient_email=recipient_email,
                        display_name=display_name,
                        otp_code=raw_otp,
                        expiry_minutes=expiry_minutes,
                        task_name=f"pwd_reset_otp_{otp_record.id}",
                    )
                )

        return Response(
            {
                "message": (
                    "If an account exists for this email address, a 6-digit "
                    "verification code has been sent."
                ),
                "expiry_minutes": expiry_minutes,
                "resend_cooldown_seconds": cooldown_seconds,
            },
            status=status.HTTP_200_OK,
        )


class PasswordResetVerifyOTPView(APIView):
    """
    Verify a 6-digit email OTP and issue a short-lived single-use reset_token.
    """

    permission_classes = [AllowAny]
    throttle_scope = "password_reset_verify"

    def post(self, request):
        serializer = PasswordResetVerifyOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        raw_otp = serializer.validated_data["otp"]

        now = timezone.now()
        with transaction.atomic():
            user = User.objects.filter(email__iexact=email, is_active=True).first()
            if user is None:
                return Response(
                    {"detail": "Invalid or expired verification code."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            otp_record = (
                PasswordResetOTP.objects.select_for_update()
                .filter(
                    user=user,
                    used_at__isnull=True,
                    invalidated_at__isnull=True,
                )
                .order_by("-created_at")
                .first()
            )

            if otp_record is None or not otp_record.is_usable:
                return Response(
                    {"detail": "Invalid or expired verification code."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if not otp_record.check_otp(raw_otp):
                otp_record.attempts += 1
                update_fields = ["attempts"]
                if otp_record.attempts >= otp_record.max_attempts:
                    otp_record.invalidated_at = now
                    update_fields.append("invalidated_at")
                otp_record.save(update_fields=update_fields)
                return Response(
                    {"detail": "Invalid or expired verification code."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            reset_token = otp_record.issue_reset_token()
            otp_record.verified_at = now
            otp_record.save(update_fields=["reset_token_hash", "verified_at"])

        return Response(
            {
                "message": "Verification code verified.",
                "reset_token": reset_token,
                "expires_at": otp_record.expires_at,
            },
            status=status.HTTP_200_OK,
        )


class PasswordResetConfirmView(APIView):
    """
    Reset a user's password using a verified reset_token (or valid 6-digit OTP).
    Invalidates all outstanding OTP sessions and existing DRF auth tokens.
    """

    permission_classes = [AllowAny]
    throttle_scope = "password_reset_confirm"

    def post(self, request):
        raw_email = (request.data.get("email") or "").strip().lower()
        target_user = (
            User.objects.filter(email__iexact=raw_email, is_active=True).first()
            if raw_email
            else None
        )
        serializer = PasswordResetConfirmSerializer(
            data=request.data,
            context={"user": target_user},
        )
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]
        reset_token = serializer.validated_data.get("reset_token")
        raw_otp = serializer.validated_data.get("otp")
        new_password = serializer.validated_data["new_password"]

        now = timezone.now()
        with transaction.atomic():
            user = User.objects.filter(email__iexact=email, is_active=True).first()
            if user is None:
                return Response(
                    {"detail": "Invalid or expired password reset session."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            otp_record = (
                PasswordResetOTP.objects.select_for_update()
                .filter(
                    user=user,
                    used_at__isnull=True,
                    invalidated_at__isnull=True,
                )
                .order_by("-created_at")
                .first()
            )
            if otp_record is None or not otp_record.is_usable:
                return Response(
                    {"detail": "Invalid or expired password reset session."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            authorized = False
            if reset_token:
                authorized = (
                    otp_record.verified_at is not None
                    and otp_record.check_reset_token(reset_token)
                )
            elif raw_otp:
                authorized = otp_record.check_otp(raw_otp)

            if not authorized:
                otp_record.attempts += 1
                update_fields = ["attempts"]
                if otp_record.attempts >= otp_record.max_attempts:
                    otp_record.invalidated_at = now
                    update_fields.append("invalidated_at")
                otp_record.save(update_fields=update_fields)
                return Response(
                    {"detail": "Invalid or expired password reset session."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            user.set_password(new_password)
            user.save(update_fields=["password"])

            otp_record.used_at = now
            otp_record.save(update_fields=["used_at"])

            # Invalidate all other outstanding reset OTP sessions for this user.
            PasswordResetOTP.objects.filter(
                user=user,
                used_at__isnull=True,
                invalidated_at__isnull=True,
            ).exclude(pk=otp_record.pk).update(invalidated_at=now)

            # Invalidate existing DRF auth tokens so old sessions must re-login.
            Token.objects.filter(user=user).delete()

        return Response(
            {
                "message": (
                    "Password reset successful. You can now sign in with your new password."
                )
            },
            status=status.HTTP_200_OK,
        )
