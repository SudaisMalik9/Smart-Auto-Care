
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import serializers

from customers.models import CustomerProfile
from notifications.email import schedule_email_task, send_welcome_email


User = get_user_model()


class RegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True,
        required=True,
        validators=[validate_password],
    )
    password_confirm = serializers.CharField(
        write_only=True,
        required=True,
    )

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "password",
            "password_confirm",
        ]
        read_only_fields = ["id"]

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({
                "password_confirm": "Passwords do not match."
            })
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        validated_data.pop("password_confirm")
        password = validated_data.pop("password")

        user = User.objects.create_user(
            password=password,
            role=User.Role.CUSTOMER,
            **validated_data,
        )

        CustomerProfile.objects.create(user=user)

        recipient_email = user.email
        display_name = user.get_full_name().strip() or user.username
        username = user.username
        transaction.on_commit(
            lambda: schedule_email_task(
                send_welcome_email,
                recipient_email=recipient_email,
                display_name=display_name,
                username=username,
                task_name=f"welcome_email_{user.id}",
            )
        )

        return user


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(
        required=False,
        allow_blank=False,
    )
    email = serializers.EmailField(
        required=False,
        allow_blank=False,
    )
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        request = self.context.get("request")

        username = attrs.get("username")
        email = attrs.get("email")

        if not username and not email:
            raise serializers.ValidationError(
                "Provide either username or email."
            )

        if username and email:
            raise serializers.ValidationError(
                "Provide username or email, not both."
            )

        if email:
            matching_users = User.objects.filter(
                email__iexact=email
            )

            if matching_users.count() != 1:
                raise serializers.ValidationError(
                    "Invalid username/email or password."
                )

            username = matching_users.first().username

        user = authenticate(
            request=request,
            username=username,
            password=attrs["password"],
        )

        if user is None:
            raise serializers.ValidationError(
                "Invalid username/email or password."
            )

        if not user.is_active:
            raise serializers.ValidationError(
                "This account is inactive."
            )

        attrs["user"] = user
        return attrs


class UserProfileSerializer(serializers.ModelSerializer):
    branch_id = serializers.SerializerMethodField()
    assigned_branch = serializers.SerializerMethodField()
    approval_status = serializers.SerializerMethodField()
    is_approved = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "role",
            "branch_id",
            "assigned_branch",
            "approval_status",
            "is_approved",
        ]
        read_only_fields = fields

    def _get_manager_branch(self, obj):
        if obj.role != User.Role.BRANCH_MANAGER:
            return None
        cached = getattr(obj, "_cached_manager_branch", False)
        if cached is not False:
            return cached
        from workshops.models import WorkshopBranch

        branch = None
        if hasattr(WorkshopBranch, "manager"):
            branch = (
                WorkshopBranch.objects.select_related("workshop")
                .filter(manager=obj, is_active=True, workshop__is_active=True)
                .first()
            )
        if branch is None:
            from staff.models import BranchStaff

            staff = (
                BranchStaff.objects.select_related("branch", "branch__workshop")
                .filter(
                    user=obj,
                    position=BranchStaff.Position.BRANCH_ADMIN,
                    is_active=True,
                    branch__is_active=True,
                    branch__workshop__is_active=True,
                )
                .first()
            )
            if staff is not None:
                branch = staff.branch
        obj._cached_manager_branch = branch
        return branch

    def _get_latest_manager_invitation(self, obj):
        if obj.role != User.Role.BRANCH_MANAGER:
            return None
        cached = getattr(obj, "_cached_manager_invitation", False)
        if cached is not False:
            return cached
        inv = None
        try:
            from workshops.models import BranchManagerInvitation

            inv = (
                BranchManagerInvitation.objects.select_related(
                    "branch", "branch__workshop"
                )
                .filter(user=obj)
                .order_by("-created_at")
                .first()
            )
        except ImportError:
            inv = None
        obj._cached_manager_invitation = inv
        return inv

    def get_branch_id(self, obj):
        branch = self._get_manager_branch(obj)
        return branch.id if branch is not None else None

    def get_assigned_branch(self, obj):
        branch = self._get_manager_branch(obj)
        if branch is None:
            return None
        return {
            "id": branch.id,
            "name": branch.name,
            "city": branch.city,
            "address": branch.address,
            "phone": branch.phone,
            "email": branch.email,
            "workshop": branch.workshop_id,
            "workshop_id": branch.workshop_id,
            "workshop_name": branch.workshop.name,
            "is_active": branch.is_active,
            "is_primary": branch.is_primary,
        }

    def get_approval_status(self, obj):
        if obj.role != User.Role.BRANCH_MANAGER:
            return ""
        if self._get_manager_branch(obj) is not None:
            return "APPROVED"
        inv = self._get_latest_manager_invitation(obj)
        if inv is not None:
            return inv.status
        return "PENDING_ADMIN_APPROVAL"

    def get_is_approved(self, obj):
        if obj.role != User.Role.BRANCH_MANAGER:
            return True
        return self._get_manager_branch(obj) is not None


class AdminUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "role",
            "is_active",
            "date_joined",
        ]
        read_only_fields = fields


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)

    def validate_email(self, value):
        return value.strip().lower()


class PasswordResetVerifyOTPSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)
    otp = serializers.CharField(required=True, min_length=6, max_length=6)

    def validate_email(self, value):
        return value.strip().lower()

    def validate_otp(self, value):
        cleaned = value.strip()
        if not cleaned.isdigit() or len(cleaned) != 6:
            raise serializers.ValidationError(
                "Verification code must be a 6-digit number."
            )
        return cleaned


class PasswordResetConfirmSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)
    reset_token = serializers.CharField(required=False, allow_blank=False)
    otp = serializers.CharField(
        required=False,
        allow_blank=False,
        min_length=6,
        max_length=6,
    )
    new_password = serializers.CharField(
        write_only=True,
        required=True,
    )
    new_password_confirm = serializers.CharField(
        write_only=True,
        required=True,
    )

    def validate_email(self, value):
        return value.strip().lower()

    def validate_otp(self, value):
        cleaned = value.strip()
        if not cleaned.isdigit() or len(cleaned) != 6:
            raise serializers.ValidationError(
                "Verification code must be a 6-digit number."
            )
        return cleaned

    def validate(self, attrs):
        if not attrs.get("reset_token") and not attrs.get("otp"):
            raise serializers.ValidationError(
                {
                    "reset_token": (
                        "Provide either a verified reset_token or a valid 6-digit otp."
                    )
                }
            )
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError(
                {"new_password_confirm": "Passwords do not match."}
            )
        user = self.context.get("user")
        validate_password(attrs["new_password"], user=user)
        return attrs
