
from rest_framework import serializers

from customers.models import CustomerVehicle
from staff.models import BranchStaff
from workshops.models import WorkshopBranch, WorkshopService

from .models import (
    Appointment,
    AppointmentAlternative,
    AppointmentStatusHistory,
)


class AppointmentCreateSerializer(serializers.ModelSerializer):
    branch = serializers.PrimaryKeyRelatedField(
        queryset=WorkshopBranch.objects.filter(
            is_active=True,
            workshop__is_active=True,
        )
    )
    vehicle = serializers.PrimaryKeyRelatedField(
        queryset=CustomerVehicle.objects.filter(is_active=True)
    )
    service = serializers.PrimaryKeyRelatedField(
        queryset=WorkshopService.objects.filter(
            is_active=True,
            branch__is_active=True,
            branch__workshop__is_active=True,
        )
    )

    class Meta:
        model = Appointment
        fields = [
            "id",
            "branch",
            "vehicle",
            "service",
            "preferred_datetime",
            "customer_notes",
        ]
        read_only_fields = ["id"]

    def validate(self, attrs):
        request = self.context["request"]
        customer = request.user.customer_profile

        vehicle = attrs["vehicle"]
        branch = attrs["branch"]
        service = attrs["service"]

        if vehicle.customer_id != customer.id:
            raise serializers.ValidationError({
                "vehicle": "You can only book appointments for your own vehicles."
            })

        if service.branch_id != branch.id:
            raise serializers.ValidationError({
                "service": "The selected service does not belong to this branch."
            })

        branch.workshop.refresh_suspension_status()
        if branch.workshop.is_suspended:
            raise serializers.ValidationError({
                "branch": "This workshop is currently suspended and cannot accept new appointments."
            })

        return attrs


class AppointmentAlternativeSerializer(serializers.ModelSerializer):
    proposed_by_name = serializers.CharField(
        source="proposed_by.username",
        read_only=True,
    )
    response_status_display = serializers.CharField(
        source="get_response_status_display",
        read_only=True,
    )

    class Meta:
        model = AppointmentAlternative
        fields = [
            "id",
            "appointment",
            "proposed_datetime",
            "proposed_by",
            "proposed_by_name",
            "response_status",
            "response_status_display",
            "customer_response_note",
            "responded_at",
            "created_at",
        ]
        read_only_fields = fields


class AppointmentStatusHistorySerializer(serializers.ModelSerializer):
    changed_by_name = serializers.CharField(
        source="changed_by.username",
        read_only=True,
    )

    class Meta:
        model = AppointmentStatusHistory
        fields = [
            "id",
            "previous_status",
            "new_status",
            "changed_by",
            "changed_by_name",
            "note",
            "created_at",
        ]
        read_only_fields = fields


class AppointmentSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(
        source="customer.user.get_full_name",
        read_only=True,
    )
    customer_email = serializers.EmailField(
        source="customer.user.email",
        read_only=True,
    )
    vehicle_details = serializers.SerializerMethodField()
    branch_name = serializers.CharField(
        source="branch.name",
        read_only=True,
    )
    workshop_name = serializers.CharField(
        source="branch.workshop.name",
        read_only=True,
    )
    service_name = serializers.CharField(
        source="service.name",
        read_only=True,
    )
    assigned_mechanic_name = serializers.CharField(
        source="assigned_mechanic.user.get_full_name",
        read_only=True,
        allow_null=True,
    )
    status_display = serializers.CharField(
        source="get_status_display",
        read_only=True,
    )
    alternatives = AppointmentAlternativeSerializer(
        many=True,
        read_only=True,
    )
    status_history = AppointmentStatusHistorySerializer(
        many=True,
        read_only=True,
    )

    class Meta:
        model = Appointment
        fields = [
            "id",
            "customer",
            "customer_name",
            "customer_email",
            "vehicle",
            "vehicle_details",
            "branch",
            "branch_name",
            "workshop_name",
            "service",
            "service_name",
            "assigned_mechanic",
            "assigned_mechanic_name",
            "preferred_datetime",
            "scheduled_datetime",
            "status",
            "status_display",
            "customer_notes",
            "rejection_reason",
            "cancellation_reason",
            "alternatives",
            "status_history",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_vehicle_details(self, obj):
        vehicle = obj.vehicle
        return {
            "id": vehicle.id,
            "make": vehicle.make,
            "model": vehicle.model,
            "year": vehicle.year,
            "registration_number": vehicle.registration_number,
            "fuel_type": vehicle.fuel_type,
            "transmission": vehicle.transmission,
        }


class AppointmentAlternativeCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = AppointmentAlternative
        fields = ["proposed_datetime"]

    def validate(self, attrs):
        appointment = self.context["appointment"]

        if appointment.status not in [
            Appointment.Status.PENDING,
            Appointment.Status.CONFIRMED,
            Appointment.Status.ALTERNATIVE_PROPOSED,
            Appointment.Status.CUSTOMER_RESPONSE_REQUIRED,
        ]:
            raise serializers.ValidationError(
                "An alternative cannot be proposed for this appointment status."
            )

        return attrs


class AppointmentDecisionSerializer(serializers.Serializer):
    reason = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=2000,
    )


class AppointmentScheduleSerializer(serializers.Serializer):
    scheduled_datetime = serializers.DateTimeField()


class AppointmentMechanicAssignmentSerializer(serializers.Serializer):
    mechanic_id = serializers.IntegerField()

    def validate_mechanic_id(self, value):
        appointment = self.context["appointment"]

        try:
            mechanic = BranchStaff.objects.select_related(
                "user",
                "branch",
            ).get(
                pk=value,
                branch=appointment.branch,
                position=BranchStaff.Position.MECHANIC,
                is_active=True,
                user__is_active=True,
            )
        except BranchStaff.DoesNotExist:
            raise serializers.ValidationError(
                "Select an active mechanic assigned to this branch."
            )

        return mechanic


class AppointmentAlternativeResponseSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(
        choices=["ACCEPT", "DECLINE"],
    )
    note = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=2000,
    )
