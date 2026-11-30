
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from customers.models import CustomerProfile
from workshops.models import Workshop

from .models import Conversation
from .serializers import ConversationSerializer, MessageSerializer


class ConversationListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    # List conversations for the logged-in customer or workshop owner.
    def get(self, request):
        if request.user.role == "CUSTOMER":
            conversations = Conversation.objects.filter(
                customer__user=request.user
            )

        elif request.user.role == "WORKSHOP_OWNER":
            conversations = Conversation.objects.filter(
                workshop__owner=request.user
            )

        else:
            return Response(
                {"detail": "You are not allowed to access chats."},
                status=status.HTTP_403_FORBIDDEN,
            )

        conversations = conversations.select_related(
            "customer__user",
            "workshop",
        ).order_by("-updated_at")

        serializer = ConversationSerializer(
            conversations,
            many=True,
        )

        return Response(serializer.data)

    # Only customers can start conversations.
    def post(self, request):
        if request.user.role != "CUSTOMER":
            return Response(
                {"detail": "Only customers can start conversations."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = ConversationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        workshop = serializer.validated_data["workshop"]

        customer_profile, _ = CustomerProfile.objects.get_or_create(
            user=request.user
        )

        conversation, created = Conversation.objects.get_or_create(
            customer=customer_profile,
            workshop=workshop,
        )

        response_serializer = ConversationSerializer(conversation)

        return Response(
            response_serializer.data,
            status=(
                status.HTTP_201_CREATED
                if created
                else status.HTTP_200_OK
            ),
        )


class ConversationMessagesView(APIView):
    permission_classes = [IsAuthenticated]

    # Confirm that the logged-in user belongs to this conversation.
    def get_conversation(self, request, conversation_id):
        conversations = Conversation.objects.select_related(
            "customer__user",
            "workshop__owner",
        )

        if request.user.role == "CUSTOMER":
            conversations = conversations.filter(
                customer__user=request.user
            )

        elif request.user.role == "WORKSHOP_OWNER":
            conversations = conversations.filter(
                workshop__owner=request.user
            )

        else:
            return None

        return get_object_or_404(
            conversations,
            id=conversation_id,
        )

    # Retrieve messages.
    def get(self, request, conversation_id):
        conversation = self.get_conversation(
            request,
            conversation_id,
        )

        if conversation is None:
            return Response(
                {"detail": "You are not allowed to access chats."},
                status=status.HTTP_403_FORBIDDEN,
            )

        messages = conversation.messages.select_related(
            "sender"
        ).all()

        serializer = MessageSerializer(messages, many=True)

        return Response(serializer.data)

    # Send a message.
    def post(self, request, conversation_id):
        conversation = self.get_conversation(
            request,
            conversation_id,
        )

        if conversation is None:
            return Response(
                {"detail": "You are not allowed to access chats."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = MessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        message = serializer.save(
            conversation=conversation,
            sender=request.user,
        )

        conversation.updated_at = timezone.now()
        conversation.save(update_fields=["updated_at"])

        return Response(
            MessageSerializer(message).data,
            status=status.HTTP_201_CREATED,
        )

class AvailableWorkshopsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role != "CUSTOMER":
            return Response(
                {"detail": "Only customers can browse workshops for chat."},
                status=status.HTTP_403_FORBIDDEN,
            )

        workshops = Workshop.objects.filter(
            is_active=True
        ).order_by("name").values(
            "id",
            "name",
            "description",
            "phone",
        )

        return Response(list(workshops))
