
from rest_framework import serializers

from .models import Conversation, Message
from workshops.models import Workshop


class MessageSerializer(serializers.ModelSerializer):
    sender_username = serializers.CharField(
        source="sender.username",
        read_only=True,
    )

    class Meta:
        model = Message
        fields = [
            "id",
            "sender_username",
            "text",
            "created_at",
            "read_at",
        ]
        read_only_fields = [
            "id",
            "sender_username",
            "created_at",
            "read_at",
        ]


class ConversationSerializer(serializers.ModelSerializer):
    workshop_id = serializers.PrimaryKeyRelatedField(
        source="workshop",
        queryset=Workshop.objects.filter(is_active=True),
        write_only=True,
    )

    workshop_name = serializers.CharField(
        source="workshop.name",
        read_only=True,
    )

    customer_name = serializers.CharField(
        source="customer.user.username",
        read_only=True,
    )

    last_message = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = [
            "id",
            "workshop_id",
            "workshop_name",
            "customer_name",
            "created_at",
            "updated_at",
            "last_message",
        ]
        read_only_fields = [
            "id",
            "workshop_name",
            "customer_name",
            "created_at",
            "updated_at",
            "last_message",
        ]

    def get_last_message(self, obj):
        message = (
            obj.messages
            .select_related("sender")
            .order_by("-created_at")
            .first()
        )

        if message is None:
            return None

        return MessageSerializer(
            message,
            context=self.context,
        ).data
