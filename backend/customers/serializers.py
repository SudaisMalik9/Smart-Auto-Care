
from django.utils import timezone
from rest_framework import serializers

from .models import (
    CustomerProfile,
    CustomerVehicle,
    MaintenanceReminder,
    VehicleServiceRecord,
)


class CustomerProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(
        source="user.username",
        read_only=True,
    )
    email = serializers.EmailField(
        source="user.email",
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

    class Meta:
        model = CustomerProfile
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "phone",
            "address",
            "city",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "created_at",
            "updated_at",
        ]


class CustomerVehicleSerializer(serializers.ModelSerializer):
    service_mileage_km = serializers.IntegerField(
        source="current_mileage",
        min_value=0,
        required=False,
    )
    last_oil_change = serializers.SerializerMethodField()

    class Meta:
        model = CustomerVehicle
        fields = [
            "id",
            "make",
            "model",
            "year",
            "registration_number",
            "vehicle_type",
            "current_mileage",
            "service_mileage_km",
            "last_oil_change",
            "color",
            "fuel_type",
            "transmission",
            "nickname",
            "notes",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "last_oil_change",
            "created_at",
            "updated_at",
        ]

    def get_last_oil_change(self, obj):
        prefetched = getattr(obj, "_prefetched_oil_changes", None)
        if prefetched is not None:
            record = prefetched[0] if prefetched else None
        else:
            record = (
                obj.service_records.filter(
                    service_type=VehicleServiceRecord.ServiceType.OIL_CHANGE
                )
                .order_by("-service_date", "-created_at")
                .first()
            )
        if record is None:
            return None
        return {
            "id": record.id,
            "oil_changed_date": record.service_date,
            "oil_change_mileage_km": record.service_mileage_km,
            "next_oil_change_date": record.next_service_date,
            "next_oil_change_mileage_km": record.next_service_mileage_km,
            "oil_type": record.oil_type,
        }


class MaintenanceReminderSerializer(serializers.ModelSerializer):
    vehicle_display = serializers.CharField(source="vehicle.__str__", read_only=True)
    vehicle_current_mileage = serializers.IntegerField(
        source="vehicle.current_mileage",
        read_only=True,
    )
    remaining_km = serializers.SerializerMethodField()

    class Meta:
        model = MaintenanceReminder
        fields = [
            "id",
            "vehicle",
            "vehicle_display",
            "vehicle_current_mileage",
            "title",
            "description",
            "interval_km",
            "last_service_mileage",
            "due_mileage",
            "warning_threshold_km",
            "due_date",
            "remaining_km",
            "status",
            "last_notified_at",
            "completed_at",
            "completed_mileage",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "vehicle_display",
            "vehicle_current_mileage",
            "remaining_km",
            "last_notified_at",
            "completed_at",
            "completed_mileage",
            "created_at",
            "updated_at",
        ]

    def get_remaining_km(self, obj):
        if obj.due_mileage is None:
            return None
        return obj.due_mileage - obj.vehicle.current_mileage

    def validate_vehicle(self, vehicle):
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            if (
                vehicle.customer.user_id != request.user.id
                or not vehicle.is_active
            ):
                raise serializers.ValidationError(
                    "Select one of your own active vehicles."
                )
        return vehicle

    def validate_status(self, value):
        if self.instance is None and value != MaintenanceReminder.Status.ACTIVE:
            raise serializers.ValidationError(
                "New reminders must start with ACTIVE status."
            )
        if value not in (
            MaintenanceReminder.Status.ACTIVE,
            MaintenanceReminder.Status.DISMISSED,
        ):
            raise serializers.ValidationError(
                "Use the complete endpoint to mark reminders completed; "
                "DUE and OVERDUE statuses are managed automatically."
            )
        return value

    def validate(self, attrs):
        instance = self.instance
        vehicle = attrs.get("vehicle") or (instance.vehicle if instance else None)
        interval_km = attrs.get(
            "interval_km",
            instance.interval_km if instance else None,
        )
        last_service_mileage = attrs.get(
            "last_service_mileage",
            instance.last_service_mileage
            if instance
            else (vehicle.current_mileage if vehicle else 0),
        )
        due_mileage = attrs.get(
            "due_mileage",
            instance.due_mileage if instance else None,
        )
        due_date = attrs.get(
            "due_date",
            instance.due_date if instance else None,
        )

        if interval_km is not None and interval_km <= 0:
            raise serializers.ValidationError(
                {"interval_km": "Interval mileage must be greater than zero."}
            )

        if due_mileage is None and interval_km is not None:
            due_mileage = last_service_mileage + interval_km
            attrs["due_mileage"] = due_mileage
            if "last_service_mileage" not in attrs and instance is None:
                attrs["last_service_mileage"] = last_service_mileage

        if due_mileage is None and due_date is None:
            raise serializers.ValidationError(
                "Provide at least one target: due_mileage, interval_km, or due_date."
            )

        return attrs


class MaintenanceReminderCompleteSerializer(serializers.Serializer):
    completed_mileage = serializers.IntegerField(min_value=0, required=False)
    auto_schedule_next = serializers.BooleanField(default=False)


class VehicleServiceRecordSerializer(serializers.ModelSerializer):
    vehicle_display = serializers.CharField(
        source="vehicle.__str__",
        read_only=True,
    )
    service_type_display = serializers.CharField(
        source="get_service_type_display",
        read_only=True,
    )
    recorded_by_name = serializers.SerializerMethodField()
    recorded_by_role = serializers.SerializerMethodField()
    branch_name = serializers.CharField(
        source="branch.name",
        read_only=True,
        default="",
    )
    auto_create_reminder = serializers.BooleanField(
        write_only=True,
        required=False,
        default=True,
    )

    class Meta:
        model = VehicleServiceRecord
        fields = [
            "id",
            "vehicle",
            "vehicle_display",
            "recorded_by",
            "recorded_by_name",
            "recorded_by_role",
            "branch",
            "branch_name",
            "repair_job",
            "service_type",
            "service_type_display",
            "service_date",
            "service_mileage_km",
            "next_service_date",
            "next_service_mileage_km",
            "oil_type",
            "notes",
            "auto_create_reminder",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "vehicle",
            "vehicle_display",
            "recorded_by",
            "recorded_by_name",
            "recorded_by_role",
            "branch_name",
            "service_type_display",
            "created_at",
            "updated_at",
        ]

    def get_recorded_by_name(self, obj):
        if obj.recorded_by is None:
            return ""
        return obj.recorded_by.get_full_name().strip() or obj.recorded_by.username

    def get_recorded_by_role(self, obj):
        if obj.recorded_by is None:
            return ""
        return obj.recorded_by.role

    def validate(self, attrs):
        instance = self.instance
        service_date = attrs.get(
            "service_date",
            instance.service_date if instance else timezone.localdate(),
        )
        service_mileage_km = attrs.get(
            "service_mileage_km",
            instance.service_mileage_km if instance else None,
        )
        next_service_date = attrs.get(
            "next_service_date",
            instance.next_service_date if instance else None,
        )
        next_service_mileage_km = attrs.get(
            "next_service_mileage_km",
            instance.next_service_mileage_km if instance else None,
        )

        if service_mileage_km is None or service_mileage_km < 0:
            raise serializers.ValidationError(
                {"service_mileage_km": "Provide a valid non-negative service mileage in km."}
            )

        if (
            next_service_mileage_km is not None
            and next_service_mileage_km <= service_mileage_km
        ):
            raise serializers.ValidationError(
                {
                    "next_service_mileage_km": (
                        "Next service mileage must be greater than current service mileage."
                    )
                }
            )

        if next_service_date is not None and next_service_date < service_date:
            raise serializers.ValidationError(
                {
                    "next_service_date": (
                        "Next service date cannot be earlier than the service date."
                    )
                }
            )

        return attrs
