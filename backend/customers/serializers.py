
from rest_framework import serializers

from .models import CustomerProfile, CustomerVehicle, MaintenanceReminder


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
            "created_at",
            "updated_at",
        ]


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
