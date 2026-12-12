
from rest_framework import serializers

from .models import Notification, DeviceToken, PushDeliveryLog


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


class PushDeliveryLogSerializer(serializers.ModelSerializer):
    platform = serializers.CharField(
        source="device_token.platform",
        read_only=True,
    )
    notification_title = serializers.CharField(
        source="notification.title",
        read_only=True,
    )

    class Meta:
        model = PushDeliveryLog
        fields = [
            "id",
            "notification",
            "notification_title",
            "device_token",
            "platform",
            "provider",
            "status",
            "provider_message_id",
            "error_message",
            "created_at",
        ]
        read_only_fields = fields
