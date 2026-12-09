
from rest_framework import serializers

from .models import Notification, DeviceToken


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = [
            "id",
            "notification_type",
            "title",
            "message",
            "related_url",
            "is_read",
            "read_at",
            "created_at",
        ]
        read_only_fields = fields


class DeviceTokenRegistrationSerializer(serializers.Serializer):
    token = serializers.CharField(
        required=True,
        trim_whitespace=True,
    )
    platform = serializers.ChoiceField(
        choices=DeviceToken.Platform.choices,
        required=True,
    )


class DeviceTokenResponseSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeviceToken
        fields = [
            "id",
            "platform",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields
