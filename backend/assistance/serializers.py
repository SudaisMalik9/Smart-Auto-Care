from rest_framework import serializers

from .models import AssistanceCategory, AssistanceRequest


class AssistanceCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = AssistanceCategory
        fields = ["id", "name", "description"]


class AssistanceRequestSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(
        source="category.name",
        read_only=True,
    )
    vehicle_name = serializers.SerializerMethodField()
    mechanic_name = serializers.CharField(
        source="mechanic.user.username",
        read_only=True,
    )

    class Meta:
        model = AssistanceRequest
        fields = [
            "id",
            "vehicle",
            "vehicle_name",
            "category",
            "category_name",
            "description",
            "status",
            "branch",
            "mechanic",
            "mechanic_name",
            "created_at",
            "updated_at",
            "accepted_at",
            "resolved_at",
        ]
        read_only_fields = [
            "id",
            "status",
            "branch",
            "mechanic",
            "created_at",
            "updated_at",
            "accepted_at",
            "resolved_at",
        ]

    def get_vehicle_name(self, obj):
        return f"{obj.vehicle.year} {obj.vehicle.make} {obj.vehicle.model}"

    def validate_vehicle(self, vehicle):
        request = self.context["request"]

        if vehicle.customer.user_id != request.user.id:
            raise serializers.ValidationError(
                "You can only select your own vehicle."
            )

        if not vehicle.is_active:
            raise serializers.ValidationError(
                "This vehicle is inactive."
            )

        return vehicle

    def validate_category(self, category):
        if not category.is_active:
            raise serializers.ValidationError(
                "This category is inactive."
            )
        return category

    def validate_description(self, value):
        if not value.strip():
            raise serializers.ValidationError(
                "Description cannot be empty."
            )
        return value.strip()