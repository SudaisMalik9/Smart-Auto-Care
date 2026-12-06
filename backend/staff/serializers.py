
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.utils import timezone

from rest_framework import serializers

from .models import (
    BranchStaff,
    MechanicInvitation,
    MechanicProfile,
    MechanicSkill,
    StaffWorkingHours,
)
from workshops.models import WorkshopBranch, WorkshopDepartment


User = get_user_model()


class MechanicSkillSerializer(serializers.ModelSerializer):
    class Meta:
        model = MechanicSkill
        fields = [
            "id",
            "name",
            "description",
        ]
        read_only_fields = fields


class MechanicProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(
        source="user.username",
        read_only=True,
    )
    first_name = serializers.CharField(
        source="user.first_name",
        read_only=True,
    )
    last_name = serializers.CharField(
        source="user.last_name",
        read_only=True,
    )
    email = serializers.EmailField(
        source="user.email",
        read_only=True,
    )
    skills = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=MechanicSkill.objects.filter(is_active=True),
        required=False,
    )

    class Meta:
        model = MechanicProfile
        fields = [
            "id",
            "username",
            "first_name",
            "last_name",
            "email",
            "skills",
            "experience_years",
            "bio",
            "is_available",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "username",
            "first_name",
            "last_name",
            "email",
            "created_at",
            "updated_at",
        ]


class StaffWorkingHoursSerializer(serializers.ModelSerializer):
    weekday_display = serializers.CharField(
        source="get_weekday_display",
        read_only=True,
    )

    class Meta:
        model = StaffWorkingHours
        fields = [
            "id",
            "weekday",
            "weekday_display",
            "is_day_off",
            "start_time",
            "end_time",
        ]
        read_only_fields = ["id", "weekday_display"]

    def validate(self, attrs):
        instance = self.instance

        is_day_off = attrs.get(
            "is_day_off",
            instance.is_day_off if instance else False,
        )
        start_time = attrs.get(
            "start_time",
            instance.start_time if instance else None,
        )
        end_time = attrs.get(
            "end_time",
            instance.end_time if instance else None,
        )

        if is_day_off:
            attrs["start_time"] = None
            attrs["end_time"] = None
        elif not start_time or not end_time:
            raise serializers.ValidationError(
                "Start and end times are required for a working day."
            )
        elif end_time <= start_time:
            raise serializers.ValidationError(
                "End time must be later than start time."
            )

        return attrs


class BranchStaffSerializer(serializers.ModelSerializer):
    username = serializers.CharField(
        source="user.username",
        read_only=True,
    )
    first_name = serializers.CharField(
        source="user.first_name",
        read_only=True,
    )
    last_name = serializers.CharField(
        source="user.last_name",
        read_only=True,
    )
    email = serializers.EmailField(
        source="user.email",
        read_only=True,
    )
    branch_name = serializers.CharField(
        source="branch.name",
        read_only=True,
    )
    mechanic_profile = serializers.SerializerMethodField()
    working_hours = StaffWorkingHoursSerializer(
        many=True,
        read_only=True,
    )

    departments = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=WorkshopDepartment.objects.filter(is_active=True),
        required=False,
    )

    class Meta:
        model = BranchStaff
        fields = [
            "id",
            "branch",
            "branch_name",
            "user",
            "username",
            "first_name",
            "last_name",
            "email",
            "position",
            "departments",
            "is_active",
            "joined_at",
            "mechanic_profile",
            "working_hours",
        ]
        read_only_fields = [
            "id",
            "branch",
            "user",
            "branch_name",
            "username",
            "first_name",
            "last_name",
            "email",
            "joined_at",
            "mechanic_profile",
            "working_hours",
        ]

    def get_mechanic_profile(self, obj):
        try:
            profile = obj.user.mechanic_profile
        except MechanicProfile.DoesNotExist:
            return None

        return MechanicProfileSerializer(profile).data

    def validate_departments(self, departments):
        branch = self.instance.branch if self.instance else None

        if branch:
            for department in departments:
                if department.branch_id != branch.id:
                    raise serializers.ValidationError(
                        "All departments must belong to this staff member's branch."
                    )

        return departments


class MechanicInvitationCreateSerializer(serializers.Serializer):
    branch_id = serializers.IntegerField()
    email = serializers.EmailField()

    def validate_branch_id(self, value):
        request = self.context["request"]

        branch = WorkshopBranch.objects.filter(
            id=value,
            workshop__owner=request.user,
            workshop__is_active=True,
            is_active=True,
        ).first()

        if branch is None:
            raise serializers.ValidationError(
                "Branch not found or you do not have permission to manage it."
            )

        return value

    def validate_email(self, value):
        return value.strip().lower()


class MechanicInvitationSerializer(serializers.ModelSerializer):
    branch_name = serializers.CharField(
        source="branch.name",
        read_only=True,
    )
    workshop_name = serializers.CharField(
        source="branch.workshop.name",
        read_only=True,
    )
    invited_by_username = serializers.CharField(
        source="invited_by.username",
        read_only=True,
    )
    is_valid = serializers.BooleanField(read_only=True)

    class Meta:
        model = MechanicInvitation
        fields = [
            "id",
            "branch",
            "branch_name",
            "workshop_name",
            "email",
            "invited_by_username",
            "token",
            "status",
            "expires_at",
            "accepted_by",
            "accepted_at",
            "is_valid",
            "created_at",
        ]
        read_only_fields = fields


class MechanicInvitationAcceptSerializer(serializers.Serializer):
    token = serializers.UUIDField()
    username = serializers.CharField(
        max_length=150,
        required=True,
    )
    password = serializers.CharField(
        write_only=True,
        required=True,
        validators=[validate_password],
    )
    password_confirm = serializers.CharField(
        write_only=True,
        required=True,
    )
    first_name = serializers.CharField(
        max_length=150,
        required=False,
        allow_blank=True,
    )
    last_name = serializers.CharField(
        max_length=150,
        required=False,
        allow_blank=True,
    )

    def validate_username(self, value):
        value = value.strip()

        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError(
                "This username is already taken."
            )

        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({
                "password_confirm": "Passwords do not match."
            })

        return attrs


class MechanicInvitationExistingUserAcceptSerializer(
    serializers.Serializer
):
    token = serializers.UUIDField()
