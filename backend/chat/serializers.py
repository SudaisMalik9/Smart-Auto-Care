from rest_framework import serializers

from .models import Conversation, Message


class MessageSerializer(serializers.ModelSerializer):
    content = serializers.CharField(
        allow_blank=False,
        trim_whitespace=True,
    )

    sender_name = serializers.CharField(
        source="sender.username",
        read_only=True,
    )

    class Meta:
        model = Message
        fields = [
            "id",
            "conversation",
            "sender",
            "sender_name",
            "content",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "conversation",
            "sender",
            "sender_name",
            "created_at",
        ]


class ConversationSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(
        source="customer.user.username",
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

    class Meta:
        model = Conversation
        fields = [
            "id",
            "customer",
            "customer_name",
            "branch",
            "branch_name",
            "workshop_name",
            "subject",
            "status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "customer",
            "customer_name",
            "branch_name",
            "workshop_name",
            "status",
            "created_at",
            "updated_at",
        ]