
from rest_framework import serializers

from appointments.models import Appointment
from staff.models import BranchStaff

from .models import (
    RepairJob,
    RepairStatusHistory,
    RepairTask,
    VehicleInspection,
    RepairApproval,
)


class RepairStatusHistorySerializer(serializers.ModelSerializer):
    changed_by_name = serializers.CharField(
        source="changed_by.username",
        read_only=True,
        default=None,
    )

    class Meta:
        model = RepairStatusHistory
        fields = (
            "id",
            "previous_status",
            "new_status",
            "changed_by",
            "changed_by_name",
            "note",
            "created_at",
        )
        read_only_fields = fields


class RepairTaskSerializer(serializers.ModelSerializer):
    assigned_mechanic_name = serializers.CharField(
        source="assigned_mechanic.user.username",
        read_only=True,
        default=None,
    )

    class Meta:
        model = RepairTask
        fields = (
            "id",
            "repair_job",
            "title",
            "description",
            "assigned_mechanic",
            "assigned_mechanic_name",
            "status",
            "estimated_minutes",
            "completed_at",
            "created_at",
        )
        read_only_fields = (
            "id",
            "repair_job",
            "completed_at",
            "created_at",
        )

    def validate_assigned_mechanic(self, mechanic):
        repair_job = self.context.get("repair_job")

        if mechanic and repair_job:
            if mechanic.branch_id != repair_job.branch_id:
                raise serializers.ValidationError(
                    "Mechanic must belong to this repair job's branch."
                )

            if (
                mechanic.position != BranchStaff.Position.MECHANIC
                or not mechanic.is_active
            ):
                raise serializers.ValidationError(
                    "Select an active mechanic."
                )

        return mechanic


class VehicleInspectionSerializer(serializers.ModelSerializer):
    inspected_by_name = serializers.CharField(
        source="inspected_by.username",
        read_only=True,
    )

    class Meta:
        model = VehicleInspection
        fields = (
            "id",
            "repair_job",
            "inspected_by",
            "inspected_by_name",
            "findings",
            "recommended_work",
            "estimated_cost",
            "created_at",
        )
        read_only_fields = (
            "id",
            "repair_job",
            "inspected_by",
            "created_at",
        )


class RepairApprovalSerializer(serializers.ModelSerializer):
    inspection_findings = serializers.CharField(
        source="inspection.findings",
        read_only=True,
    )

    class Meta:
        model = RepairApproval
        fields = (
            "id",
            "repair_job",
            "inspection",
            "inspection_findings",
            "amount",
            "decision",
            "customer_note",
            "responded_at",
            "created_at",
        )
        read_only_fields = fields


class RepairJobCreateSerializer(serializers.Serializer):
    appointment_id = serializers.IntegerField()
    customer_concern = serializers.CharField(
        required=False,
        allow_blank=True,
    )
    internal_notes = serializers.CharField(
        required=False,
        allow_blank=True,
    )
    assigned_mechanic = serializers.PrimaryKeyRelatedField(
        queryset=BranchStaff.objects.filter(
            is_active=True,
            position=BranchStaff.Position.MECHANIC,
        ),
        required=False,
        allow_null=True,
    )

    def validate_appointment_id(self, value):
        try:
            appointment = Appointment.objects.select_related(
                "customer",
                "vehicle",
                "branch",
            ).get(pk=value)
        except Appointment.DoesNotExist:
            raise serializers.ValidationError(
                "Appointment does not exist."
            )

        if appointment.status not in (
            Appointment.Status.CONFIRMED,
            Appointment.Status.IN_PROGRESS,
        ):
            raise serializers.ValidationError(
                "Only confirmed or in-progress appointments "
                "can be received for repair."
            )

        if RepairJob.objects.filter(appointment=appointment).exists():
            raise serializers.ValidationError(
                "A repair job already exists for this appointment."
            )

        self.context["appointment"] = appointment
        return value

    def validate(self, attrs):
        mechanic = attrs.get("assigned_mechanic")
        appointment = self.context.get("appointment")

        if mechanic and appointment:
            if mechanic.branch_id != appointment.branch_id:
                raise serializers.ValidationError({
                    "assigned_mechanic": (
                        "Mechanic must belong to the appointment branch."
                    )
                })

        return attrs


class RepairJobSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(
        source="customer.user.username",
        read_only=True,
    )
    customer_email = serializers.EmailField(
        source="customer.user.email",
        read_only=True,
    )
    vehicle_name = serializers.SerializerMethodField()
    registration_number = serializers.CharField(
        source="vehicle.registration_number",
        read_only=True,
    )
    branch_name = serializers.CharField(
        source="branch.name",
        read_only=True,
    )
    workshop_name = serializers.CharField(
        source="branch.workshop.name",
        read_only=True,
    )
    mechanic_name = serializers.CharField(
        source="assigned_mechanic.user.username",
        read_only=True,
        default=None,
    )
    inspections = VehicleInspectionSerializer(many=True, read_only=True)
    tasks = RepairTaskSerializer(many=True, read_only=True)
    approvals = RepairApprovalSerializer(many=True, read_only=True)
    status_history = RepairStatusHistorySerializer(
        many=True,
        read_only=True,
    )

    class Meta:
        model = RepairJob
        fields = (
            "id",
            "job_number",
            "appointment",
            "branch",
            "branch_name",
            "workshop_name",
            "customer",
            "customer_name",
            "customer_email",
            "vehicle",
            "vehicle_name",
            "registration_number",
            "assigned_mechanic",
            "mechanic_name",
            "status",
            "received_at",
            "started_at",
            "completed_at",
            "customer_concern",
            "internal_notes",
            "inspections",
            "tasks",
            "approvals",
            "status_history",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_vehicle_name(self, obj):
        return str(obj.vehicle)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")

        if request is None or not request.user.is_authenticated:
            data.pop("internal_notes", None)
            return data

        user = request.user

        is_admin = user.role == "ADMIN"

        is_workshop_owner = (
            user.role == "WORKSHOP_OWNER"
            and instance.branch.workshop.owner_id == user.id
        )

        is_branch_manager = (
            user.role == "BRANCH_MANAGER"
            and instance.branch.manager_id == user.id
        )

        is_non_mechanic_staff = (
            user.role not in ("MECHANIC", "CUSTOMER")
            and not is_admin
            and not is_workshop_owner
            and not is_branch_manager
            and BranchStaff.objects.filter(
                user=user,
                branch=instance.branch,
                is_active=True,
            ).exclude(
                position=BranchStaff.Position.MECHANIC
            ).exists()
        )

        if not (
            is_admin
            or is_workshop_owner
            or is_branch_manager
            or is_non_mechanic_staff
        ):
            data.pop("internal_notes", None)

        return data
