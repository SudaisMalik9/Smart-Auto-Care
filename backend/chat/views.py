

from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from customers.models import CustomerProfile
from staff.models import BranchStaff
from workshops.models import WorkshopBranch

from .models import Conversation
from .serializers import ConversationSerializer, MessageSerializer


def get_user_conversations(user):
    """Return only conversations the authenticated user may access."""

    if user.role == "CUSTOMER":
        return Conversation.objects.filter(
            customer__user=user
        ).select_related(
            "customer__user",
            "branch__workshop",
        )

    if user.role == "WORKSHOP_OWNER":
        return Conversation.objects.filter(
            branch__workshop__owner=user
        ).select_related(
            "customer__user",
            "branch__workshop",
        )

    # Mechanics and other authorized branch staff.
    if BranchStaff.objects.filter(
        user=user,
        is_active=True,
    ).exists():
        return Conversation.objects.filter(
            branch__staff_members__user=user,
            branch__staff_members__is_active=True,
        ).select_related(
            "customer__user",
            "branch__workshop",
        ).distinct()

    return Conversation.objects.none()


class ConversationListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        conversations = get_user_conversations(request.user)
        serializer = ConversationSerializer(
            conversations,
            many=True,
        )
        return Response(serializer.data)

    def post(self, request):
        if request.user.role != "CUSTOMER":
            return Response(
                {"detail": "Only customers can start conversations."},
                status=status.HTTP_403_FORBIDDEN,
            )

        branch_id = request.data.get("branch")

        try:
            branch_id = int(branch_id)
        except (TypeError, ValueError):
            raise ValidationError({"branch": "A valid branch ID is required."})

        branch = get_object_or_404(
            WorkshopBranch,
            pk=branch_id,
            is_active=True,
            workshop__is_active=True,
        )

        customer = get_object_or_404(
            CustomerProfile,
            user=request.user,
        )

        serializer = ConversationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        conversation = serializer.save(
    customer=customer,
    branch=branch,
)

        return Response(
            ConversationSerializer(conversation).data,
            status=status.HTTP_201_CREATED,
        )


class ConversationMessageListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get_conversation(self, request, conversation_id):
        return get_object_or_404(
            get_user_conversations(request.user),
            pk=conversation_id,
        )

    def get(self, request, conversation_id):
        conversation = self.get_conversation(
            request,
            conversation_id,
        )

        messages = conversation.messages.select_related("sender")
        serializer = MessageSerializer(messages, many=True)
        return Response(serializer.data)

    def post(self, request, conversation_id):
        conversation = self.get_conversation(
            request,
            conversation_id,
        )

        if conversation.status != Conversation.Status.OPEN:
            return Response(
                {"detail": "This conversation is closed."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = MessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        message = serializer.save(
            conversation=conversation,
            sender=request.user,
        )

        conversation.save(update_fields=["updated_at"])

        return Response(
            MessageSerializer(message).data,
            status=status.HTTP_201_CREATED,
        )
