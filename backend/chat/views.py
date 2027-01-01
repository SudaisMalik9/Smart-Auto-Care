
from django.db import transaction
from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from customers.models import CustomerProfile
from notifications.models import Notification
from notifications.services import create_notification
from staff.models import BranchStaff
from workshops.access import managed_branches_for_user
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

    if user.role == "BRANCH_MANAGER":
        return Conversation.objects.filter(
            branch__in=managed_branches_for_user(user)
        ).select_related(
            "customer__user",
            "branch__workshop",
        ).distinct()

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


def notify_chat_message_recipients(conversation, sender, message_content=""):
    """
    Notify the other participants when a chat message is sent.

    Customer messages notify the workshop owner, branch manager, and active
    branch staff. Workshop-side messages notify the customer.
    Recipients are deduplicated and the sender is excluded.
    """

    customer_user = conversation.customer.user

    if sender.pk == customer_user.pk:
        recipients = {
            conversation.branch.workshop.owner_id:
                conversation.branch.workshop.owner,
        }

        if conversation.branch.manager_id:
            recipients[conversation.branch.manager_id] = (
                conversation.branch.manager
            )

        branch_staff = BranchStaff.objects.filter(
            branch=conversation.branch,
            is_active=True,
        ).select_related("user")

        for staff_member in branch_staff:
            recipients[staff_member.user_id] = staff_member.user

        recipients.pop(sender.pk, None)
        sender_label = sender.get_full_name().strip() or sender.username

    else:
        recipients = {
            customer_user.pk: customer_user,
        }
        sender_label = (
            conversation.branch.workshop.name
            or sender.get_full_name().strip()
            or sender.username
        )

    cleaned_preview = " ".join((message_content or "").split()).strip()
    if len(cleaned_preview) > 140:
        cleaned_preview = f"{cleaned_preview[:137].rstrip()}..."

    conversation_name = (
        conversation.subject.strip()
        or conversation.branch.name
    )

    if cleaned_preview:
        notification_body = f"{sender_label}: {cleaned_preview}"
    else:
        notification_body = (
            f"{sender_label} sent a message in '{conversation_name}'."
        )

    for recipient in recipients.values():
        create_notification(
            recipient=recipient,
            notification_type=Notification.NotificationType.SYSTEM,
            title="New chat message",
            message=notification_body,
            related_url=(
                f"/chat/conversations/{conversation.pk}/messages/"
            ),
            send_push=True,
            send_email=False,
            allow_duplicate=True,
        )


class ConversationListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        conversations = get_user_conversations(request.user)
        branch_id = request.query_params.get("branch")
        if branch_id:
            if not str(branch_id).isdigit():
                raise ValidationError(
                    {"branch": "Branch ID must be a valid integer."}
                )
            conversations = conversations.filter(branch_id=int(branch_id))
        serializer = ConversationSerializer(
            conversations,
            many=True,
        )
        return Response(serializer.data)

    @transaction.atomic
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
            raise ValidationError(
                {"branch": "A valid branch ID is required."}
            )

        branch = get_object_or_404(
            WorkshopBranch.objects.select_related("workshop", "workshop__owner"),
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

        create_notification(
            recipient=branch.workshop.owner,
            notification_type=Notification.NotificationType.SYSTEM,
            title="New customer conversation",
            message=(
                f"{request.user.username} started a conversation with "
                f"{branch.workshop.name} - {branch.name}."
            ),
            related_url=f"/chat/conversations/{conversation.pk}/messages/",
            send_push=True,
            send_email=False,
        )

        if branch.manager_id and branch.manager_id != branch.workshop.owner_id:
            create_notification(
                recipient=branch.manager,
                notification_type=Notification.NotificationType.SYSTEM,
                title="New customer conversation",
                message=(
                    f"{request.user.username} started a conversation with "
                    f"{branch.workshop.name} - {branch.name}."
                ),
                related_url=f"/chat/conversations/{conversation.pk}/messages/",
                send_push=True,
                send_email=False,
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

    @transaction.atomic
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

        notify_chat_message_recipients(
            conversation=conversation,
            sender=request.user,
            message_content=message.content,
        )

        return Response(
            MessageSerializer(message).data,
            status=status.HTTP_201_CREATED,
        )
