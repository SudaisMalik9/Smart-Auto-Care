
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from accounts.models import User

from .models import (
    Workshop,
    WorkshopModerationLog,
    WorkshopReapprovalRequest,
    WorkshopOwnerApplication,
    WorkshopBranch,
    BranchOperatingHours,
    WorkshopDepartment,
    WorkshopService,
    BranchManagerInvitation,
)


class WorkshopOwnerApplicationSerializer(serializers.ModelSerializer):
    applicant_username = serializers.CharField(
        source="applicant.username",
        read_only=True,
    )
    business_document = serializers.FileField(
        write_only=True,
        required=True,
    )
    has_business_document = serializers.SerializerMethodField()

    class Meta:
        model = WorkshopOwnerApplication
        fields = [
            "id",
            "applicant_username",
            "business_name",
            "business_email",
            "business_phone",
            "business_address",
            "city",
            "description",
            "business_document",
            "has_business_document",
            "status",
            "admin_note",
            "reviewed_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "applicant_username",
            "has_business_document",
            "status",
            "admin_note",
            "reviewed_at",
            "created_at",
            "updated_at",
        ]

    def get_has_business_document(self, obj):
        return bool(obj.business_document)

    def validate(self, attrs):
        request = self.context.get("request")

        if request and request.user.is_authenticated:
            existing = WorkshopOwnerApplication.objects.filter(
                applicant=request.user,
                status=WorkshopOwnerApplication.Status.PENDING,
            )

            if self.instance:
                existing = existing.exclude(pk=self.instance.pk)

            if existing.exists():
                raise serializers.ValidationError(
                    "You already have a pending Workshop Owner application."
                )

        return attrs


class WorkshopOwnerApplicationReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkshopOwnerApplication
        fields = ["status", "admin_note"]

    def validate_status(self, value):
        if value not in [
            WorkshopOwnerApplication.Status.APPROVED,
            WorkshopOwnerApplication.Status.REJECTED,
        ]:
            raise serializers.ValidationError(
                "An application can only be approved or rejected."
            )
        return value

    def validate(self, attrs):
        if attrs["status"] == WorkshopOwnerApplication.Status.REJECTED:
            if not attrs.get("admin_note", "").strip():
                raise serializers.ValidationError({
                    "admin_note": "A rejection reason is required."
                })

        return attrs


class WorkshopSerializer(serializers.ModelSerializer):
    owner_username = serializers.CharField(
        source="owner.username",
        read_only=True,
    )

    class Meta:
        model = Workshop
        fields = [
            "id",
            "owner_username",
            "name",
            "description",
            "email",
            "phone",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "owner_username",
            "is_active",
            "created_at",
            "updated_at",
        ]


class WorkshopBranchSerializer(serializers.ModelSerializer):
    workshop = serializers.PrimaryKeyRelatedField(read_only=True)
    workshop_id = serializers.IntegerField(source="workshop.id", read_only=True)
    workshop_name = serializers.CharField(source="workshop.name", read_only=True)
    manager = serializers.PrimaryKeyRelatedField(read_only=True)
    manager_username = serializers.CharField(
        source="manager.username",
        read_only=True,
        allow_null=True,
    )
    manager_email = serializers.EmailField(
        source="manager.email",
        read_only=True,
        allow_null=True,
    )
    manager_name = serializers.SerializerMethodField()

    class Meta:
        model = WorkshopBranch
        fields = [
            "id",
            "workshop",
            "workshop_id",
            "workshop_name",
            "name",
            "description",
            "address",
            "city",
            "phone",
            "email",
            "is_primary",
            "is_active",
            "manager",
            "manager_username",
            "manager_email",
            "manager_name",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "workshop",
            "workshop_id",
            "workshop_name",
            "is_active",
            "manager",
            "manager_username",
            "manager_email",
            "manager_name",
            "created_at",
            "updated_at",
        ]

    def get_manager_name(self, obj):
        if not obj.manager_id:
            return ""
        full = obj.manager.get_full_name().strip()
        return full or obj.manager.username


class BranchOperatingHoursSerializer(serializers.ModelSerializer):
    weekday_display = serializers.CharField(
        source="get_weekday_display",
        read_only=True,
    )
    branch = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = BranchOperatingHours
        fields = [
            "id",
            "branch",
            "weekday",
            "weekday_display",
            "is_closed",
            "opening_time",
            "closing_time",
        ]
        read_only_fields = ["id", "branch", "weekday_display"]

    def validate(self, attrs):
        current = self.instance

        is_closed = attrs.get(
            "is_closed",
            current.is_closed if current else False,
        )
        opening_time = attrs.get(
            "opening_time",
            current.opening_time if current else None,
        )
        closing_time = attrs.get(
            "closing_time",
            current.closing_time if current else None,
        )

        if is_closed:
            attrs["opening_time"] = None
            attrs["closing_time"] = None
        elif not opening_time or not closing_time:
            raise serializers.ValidationError(
                "Opening and closing times are required."
            )
        elif closing_time <= opening_time:
            raise serializers.ValidationError(
                "Closing time must be later than opening time."
            )

        return attrs


class WorkshopDepartmentSerializer(serializers.ModelSerializer):
    branch = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = WorkshopDepartment
        fields = [
            "id",
            "branch",
            "name",
            "description",
            "is_active",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "branch",
            "is_active",
            "created_at",
        ]


class WorkshopServiceSerializer(serializers.ModelSerializer):
    branch = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = WorkshopService
        fields = [
            "id",
            "branch",
            "department",
            "name",
            "description",
            "price",
            "estimated_duration_minutes",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "branch",
            "is_active",
            "created_at",
            "updated_at",
        ]

    def validate(self, attrs):
        current = self.instance
        branch = (
            current.branch if current
            else self.context.get("branch")
        )
        department = attrs.get(
            "department",
            current.department if current else None,
        )

        if department and branch and department.branch_id != branch.id:
            raise serializers.ValidationError({
                "department": (
                    "The selected department must belong to this branch."
                )
            })

        if "price" in attrs and attrs["price"] < 0:
            raise serializers.ValidationError({
                "price": "Price cannot be negative."
            })

        if (
            "estimated_duration_minutes" in attrs
            and attrs["estimated_duration_minutes"] <= 0
        ):
            raise serializers.ValidationError({
                "estimated_duration_minutes": (
                    "Duration must be greater than zero."
                )
            })

        return attrs


class PublicWorkshopServiceSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(
        source="department.name",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = WorkshopService
        fields = [
            "id",
            "branch",
            "department",
            "department_name",
            "name",
            "description",
            "price",
            "estimated_duration_minutes",
        ]
        read_only_fields = fields


class PublicWorkshopBranchSummarySerializer(serializers.ModelSerializer):
    workshop_id = serializers.IntegerField(source="workshop.id", read_only=True)
    workshop_name = serializers.CharField(source="workshop.name", read_only=True)
    operating_hours = BranchOperatingHoursSerializer(many=True, read_only=True)
    service_count = serializers.SerializerMethodField()
    min_price = serializers.SerializerMethodField()

    class Meta:
        model = WorkshopBranch
        fields = [
            "id",
            "workshop_id",
            "workshop_name",
            "name",
            "address",
            "city",
            "phone",
            "email",
            "is_primary",
            "operating_hours",
            "service_count",
            "min_price",
        ]
        read_only_fields = fields

    def _active_services(self, obj):
        if hasattr(obj, "active_services"):
            return obj.active_services
        return list(obj.services.filter(is_active=True))

    def get_service_count(self, obj):
        return len(self._active_services(obj))

    def get_min_price(self, obj):
        services = self._active_services(obj)
        if not services:
            return None
        return str(min(service.price for service in services))


class PublicWorkshopBranchDetailSerializer(PublicWorkshopBranchSummarySerializer):
    departments = serializers.SerializerMethodField()
    services = serializers.SerializerMethodField()

    class Meta(PublicWorkshopBranchSummarySerializer.Meta):
        fields = PublicWorkshopBranchSummarySerializer.Meta.fields + [
            "departments",
            "services",
        ]
        read_only_fields = fields

    def get_departments(self, obj):
        departments = (
            obj.active_departments
            if hasattr(obj, "active_departments")
            else obj.departments.filter(is_active=True).order_by("name")
        )
        return WorkshopDepartmentSerializer(departments, many=True).data

    def get_services(self, obj):
        services = self._active_services(obj)
        return PublicWorkshopServiceSerializer(services, many=True).data


class PublicWorkshopListSerializer(serializers.ModelSerializer):
    branches = serializers.SerializerMethodField()

    class Meta:
        model = Workshop
        fields = [
            "id",
            "name",
            "description",
            "email",
            "phone",
            "branches",
        ]
        read_only_fields = fields

    def get_branches(self, obj):
        branches = (
            obj.active_branches
            if hasattr(obj, "active_branches")
            else obj.branches.filter(is_active=True).order_by("-is_primary", "name")
        )
        return PublicWorkshopBranchSummarySerializer(branches, many=True).data


class PublicWorkshopDetailSerializer(serializers.ModelSerializer):
    branches = serializers.SerializerMethodField()

    class Meta:
        model = Workshop
        fields = [
            "id",
            "name",
            "description",
            "email",
            "phone",
            "branches",
        ]
        read_only_fields = fields

    def get_branches(self, obj):
        branches = (
            obj.active_branches
            if hasattr(obj, "active_branches")
            else obj.branches.filter(is_active=True).order_by("-is_primary", "name")
        )
        return PublicWorkshopBranchDetailSerializer(branches, many=True).data


class WorkshopModerationSerializer(serializers.ModelSerializer):
    workshop_id = serializers.IntegerField(source="id", read_only=True)
    owner_username = serializers.CharField(source="owner.username", read_only=True)
    owner = serializers.CharField(source="owner.username", read_only=True)
    reason = serializers.CharField(source="suspension_reason", read_only=True)
    indefinite = serializers.BooleanField(
        source="suspension_is_indefinite",
        read_only=True,
    )
    suspended_by_username = serializers.CharField(
        source="suspended_by.username",
        read_only=True,
        allow_null=True,
    )
    latest_reapproval_request = serializers.SerializerMethodField()

    class Meta:
        model = Workshop
        fields = [
            "id",
            "workshop_id",
            "name",
            "owner",
            "owner_username",
            "is_active",
            "is_suspended",
            "reason",
            "suspension_reason",
            "indefinite",
            "suspension_is_indefinite",
            "suspension_until",
            "suspended_at",
            "suspended_by_username",
            "latest_reapproval_request",
        ]
        read_only_fields = fields

    def get_latest_reapproval_request(self, obj):
        latest = obj.reapproval_requests.order_by("-created_at").first()
        if latest is None:
            return None
        return {
            "id": latest.id,
            "status": latest.status,
            "message": latest.message,
            "admin_note": latest.admin_note,
            "created_at": latest.created_at,
            "reviewed_at": latest.reviewed_at,
        }


class WorkshopSuspendSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=1000, trim_whitespace=True)
    indefinite = serializers.BooleanField(default=False)
    duration = serializers.IntegerField(required=False, allow_null=True)
    unit = serializers.ChoiceField(
        choices=["minutes", "hours", "days"],
        required=False,
        allow_null=True,
        allow_blank=True,
    )

    def validate_reason(self, value):
        if not value.strip():
            raise serializers.ValidationError("A suspension reason is required.")
        return value.strip()

    def validate(self, attrs):
        indefinite = attrs.get("indefinite", False)
        duration = attrs.get("duration")
        unit = (attrs.get("unit") or "").strip().lower()

        has_duration = duration is not None
        has_unit = bool(unit)

        if indefinite and (has_duration or has_unit):
            raise serializers.ValidationError(
                "Choose either a timed suspension duration OR indefinite "
                "suspension — both cannot be selected at the same time."
            )

        if not indefinite:
            if not has_duration or duration < 1 or duration > 525600:
                raise serializers.ValidationError(
                    {
                        "duration": (
                            "Enter a positive whole number between 1 and "
                            "525600 for temporary suspension."
                        )
                    }
                )
            if unit not in ("minutes", "hours", "days"):
                raise serializers.ValidationError(
                    {"unit": "Select a valid unit: minutes, hours, or days."}
                )
            attrs["unit"] = unit
        else:
            attrs["duration"] = None
            attrs["unit"] = ""

        return attrs


class WorkshopReactivateSerializer(serializers.Serializer):
    reason = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=1000,
        default="Suspension lifted by admin",
    )


class WorkshopModerationLogSerializer(serializers.ModelSerializer):
    performed_by_username = serializers.CharField(
        source="performed_by.username",
        read_only=True,
        allow_null=True,
    )
    action_display = serializers.CharField(
        source="get_action_display",
        read_only=True,
    )

    class Meta:
        model = WorkshopModerationLog
        fields = [
            "id",
            "workshop",
            "action",
            "action_display",
            "reason",
            "indefinite",
            "duration",
            "unit",
            "suspension_until",
            "performed_by_username",
            "created_at",
        ]
        read_only_fields = fields


class WorkshopReapprovalRequestSerializer(serializers.ModelSerializer):
    workshop_name = serializers.CharField(source="workshop.name", read_only=True)
    requested_by_username = serializers.CharField(
        source="requested_by.username",
        read_only=True,
    )
    reviewed_by_username = serializers.CharField(
        source="reviewed_by.username",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = WorkshopReapprovalRequest
        fields = [
            "id",
            "workshop",
            "workshop_name",
            "requested_by_username",
            "message",
            "status",
            "admin_note",
            "reviewed_by_username",
            "reviewed_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "workshop_name",
            "requested_by_username",
            "status",
            "admin_note",
            "reviewed_by_username",
            "reviewed_at",
            "created_at",
            "updated_at",
        ]

    def validate_message(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError(
                "Please explain why your workshop should be re-approved."
            )
        if len(cleaned) > 2000:
            raise serializers.ValidationError(
                "Message must not exceed 2000 characters."
            )
        return cleaned

    def validate_workshop(self, workshop):
        request = self.context.get("request")
        if request and workshop.owner_id != request.user.id:
            raise serializers.ValidationError(
                "You can only request re-approval for your own workshop."
            )

        workshop.refresh_suspension_status(save=True)
        if not workshop.is_suspended:
            raise serializers.ValidationError(
                "This workshop is not currently suspended."
            )

        if WorkshopReapprovalRequest.objects.filter(
            workshop=workshop,
            status=WorkshopReapprovalRequest.Status.PENDING,
        ).exists():
            raise serializers.ValidationError(
                "A pending re-approval request already exists for this workshop."
            )

        return workshop


class WorkshopReapprovalReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkshopReapprovalRequest
        fields = ["status", "admin_note"]

    def validate_status(self, value):
        if value not in (
            WorkshopReapprovalRequest.Status.APPROVED,
            WorkshopReapprovalRequest.Status.REJECTED,
        ):
            raise serializers.ValidationError(
                "Re-approval request can only be APPROVED or REJECTED."
            )
        return value

    def validate(self, attrs):
        if attrs["status"] == WorkshopReapprovalRequest.Status.REJECTED:
            if not (attrs.get("admin_note") or "").strip():
                raise serializers.ValidationError(
                    {"admin_note": "A rejection reason is required."}
                )
        return attrs


class BranchManagerInvitationSerializer(serializers.ModelSerializer):
    acceptance_token = serializers.UUIDField(source="token", read_only=True)
    branch_name = serializers.CharField(source="branch.name", read_only=True)
    branch_city = serializers.CharField(source="branch.city", read_only=True)
    workshop_id = serializers.IntegerField(source="branch.workshop_id", read_only=True)
    workshop_name = serializers.CharField(
        source="branch.workshop.name",
        read_only=True,
    )
    applicant_username = serializers.CharField(
        source="user.username",
        read_only=True,
        allow_null=True,
    )
    applicant_name = serializers.SerializerMethodField()
    invited_by_username = serializers.CharField(
        source="invited_by.username",
        read_only=True,
    )
    invited_by_name = serializers.SerializerMethodField()
    reviewed_by_username = serializers.CharField(
        source="reviewed_by.username",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = BranchManagerInvitation
        fields = [
            "id",
            "token",
            "acceptance_token",
            "email",
            "phone",
            "branch",
            "branch_name",
            "branch_city",
            "workshop_id",
            "workshop_name",
            "user",
            "applicant_username",
            "applicant_name",
            "invited_by",
            "invited_by_username",
            "invited_by_name",
            "status",
            "admin_note",
            "reviewed_by_username",
            "reviewed_at",
            "accepted_at",
            "expires_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_applicant_name(self, obj):
        if not obj.user_id:
            return ""
        full = obj.user.get_full_name().strip()
        return full or obj.user.username

    def get_invited_by_name(self, obj):
        if not obj.invited_by_id:
            return ""
        full = obj.invited_by.get_full_name().strip()
        return full or obj.invited_by.username


class BranchManagerInvitationCreateSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def validate_email(self, value):
        cleaned = value.strip().lower()
        existing_user = User.objects.filter(email__iexact=cleaned).first()
        if existing_user and existing_user.role in (
            User.Role.ADMIN,
            User.Role.WORKSHOP_OWNER,
        ):
            raise serializers.ValidationError(
                "Admin and Workshop Owner accounts cannot be invited as Branch Managers."
            )
        return cleaned


class BranchManagerInvitationAcceptSerializer(serializers.Serializer):
    token = serializers.CharField(trim_whitespace=True)


class BranchManagerInvitationRegisterSerializer(serializers.Serializer):
    token = serializers.CharField(trim_whitespace=True)
    email = serializers.EmailField()
    username = serializers.CharField(max_length=150, trim_whitespace=True)
    first_name = serializers.CharField(max_length=150, trim_whitespace=True)
    last_name = serializers.CharField(max_length=150, trim_whitespace=True)
    phone = serializers.CharField(
        max_length=30,
        required=False,
        allow_blank=True,
        default="",
    )
    password = serializers.CharField(write_only=True, validators=[validate_password])
    password_confirm = serializers.CharField(write_only=True)

    def validate_email(self, value):
        return value.strip().lower()

    def validate_username(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Username is required.")
        return cleaned

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError(
                {"password_confirm": "Passwords do not match."}
            )
        return attrs


class BranchManagerInvitationReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = BranchManagerInvitation
        fields = ["status", "admin_note"]

    def validate_status(self, value):
        if value not in (
            BranchManagerInvitation.Status.APPROVED,
            BranchManagerInvitation.Status.REJECTED,
        ):
            raise serializers.ValidationError(
                "Branch Manager request can only be APPROVED or REJECTED."
            )
        return value

    def validate(self, attrs):
        if attrs["status"] == BranchManagerInvitation.Status.REJECTED:
            if not (attrs.get("admin_note") or "").strip():
                raise serializers.ValidationError(
                    {"admin_note": "A rejection reason is required."}
                )
        return attrs
