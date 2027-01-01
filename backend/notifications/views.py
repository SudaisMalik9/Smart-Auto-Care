
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User

from .email import send_email_for_notification
from .models import Notification, DeviceToken, PushDeliveryLog
from .push import dispatch_push_for_notification
from .serializers import (
    NotificationSerializer,
    DeviceTokenRegistrationSerializer,
    DeviceTokenResponseSerializer,
    PushDeliveryLogSerializer,
)
from .services import create_notification


class NotificationListView(generics.ListAPIView):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Notification.objects.filter(
            recipient=self.request.user
        ).order_by("-created_at")


class NotificationDetailView(generics.RetrieveDestroyAPIView):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Notification.objects.filter(
            recipient=self.request.user
        )


class UnreadNotificationCountView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        unread_count = Notification.objects.filter(
            recipient=request.user,
            is_read=False,
        ).count()

        return Response({"unread_count": unread_count})


class MarkNotificationReadView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        notification = get_object_or_404(
            Notification,
            pk=pk,
            recipient=request.user,
        )

        if not notification.is_read:
            notification.is_read = True
            notification.read_at = timezone.now()
            notification.save(
                update_fields=["is_read", "read_at"]
            )

        return Response(
            NotificationSerializer(notification).data,
            status=status.HTTP_200_OK,
        )


class MarkAllNotificationsReadView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request):
        now = timezone.now()

        updated_count = Notification.objects.filter(
            recipient=request.user,
            is_read=False,
        ).update(
            is_read=True,
            read_at=now,
        )

        return Response({
            "message": "All notifications marked as read.",
            "updated_count": updated_count,
        })


class DeviceTokenRegistrationView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        devices = DeviceToken.objects.filter(
            user=request.user,
            is_active=True,
        ).order_by("-updated_at")

        return Response(
            DeviceTokenResponseSerializer(devices, many=True).data,
            status=status.HTTP_200_OK,
        )

    def post(self, request):
        serializer = DeviceTokenRegistrationSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)

        token = serializer.validated_data["token"]
        platform = serializer.validated_data["platform"]

        try:
            with transaction.atomic():
                device_token, created = (
                    DeviceToken.objects.get_or_create(
                        token=token,
                        defaults={
                            "user": request.user,
                            "platform": platform,
                            "is_active": True,
                        },
                    )
                )

                if not created:
                    if device_token.user_id != request.user.id:
                        if device_token.is_active:
                            return Response(
                                {
                                    "detail": (
                                        "This device token is already "
                                        "registered to another account."
                                    )
                                },
                                status=status.HTTP_409_CONFLICT,
                            )
                        device_token.user = request.user

                    device_token.platform = platform
                    device_token.is_active = True
                    device_token.save(
                        update_fields=[
                            "user",
                            "platform",
                            "is_active",
                            "updated_at",
                        ]
                    )

        except IntegrityError:
            return Response(
                {"detail": "Device token registration conflict."},
                status=status.HTTP_409_CONFLICT,
            )

        return Response(
            DeviceTokenResponseSerializer(device_token).data,
            status=(
                status.HTTP_201_CREATED
                if created
                else status.HTTP_200_OK
            ),
        )

    def delete(self, request):
        serializer = DeviceTokenRegistrationSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)

        token = serializer.validated_data["token"]

        device_token = DeviceToken.objects.filter(
            user=request.user,
            token=token,
            is_active=True,
        ).first()

        if device_token is None:
            return Response(
                {"detail": "Active device token not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        device_token.is_active = False
        device_token.save(
            update_fields=["is_active", "updated_at"]
        )

        return Response(
            {"message": "Device token deactivated."},
            status=status.HTTP_200_OK,
        )


class PushDeliveryLogListView(generics.ListAPIView):
    serializer_class = PushDeliveryLogSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = PushDeliveryLog.objects.select_related(
            "notification",
            "device_token",
        ).order_by("-created_at")

        if self.request.user.role == User.Role.ADMIN:
            return queryset

        return queryset.filter(notification__recipient=self.request.user)


class TestPushNotificationView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        active_devices_count = DeviceToken.objects.filter(
            user=request.user,
            is_active=True,
        ).count()

        if active_devices_count == 0:
            return Response(
                {
                    "detail": (
                        "No active device tokens registered for this account."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        title = str(
            request.data.get("title") or "Smart Auto Care Test Notification"
        ).strip()
        message = str(
            request.data.get("message")
            or "Push notifications are configured and working."
        ).strip()

        notification = create_notification(
            recipient=request.user,
            notification_type=Notification.NotificationType.SYSTEM,
            title=title[:200],
            message=message,
            send_push=False,
            send_email=False,
        )

        deliveries = dispatch_push_for_notification(notification.id)

        return Response(
            {
                "notification": NotificationSerializer(notification).data,
                "deliveries": PushDeliveryLogSerializer(
                    deliveries,
                    many=True,
                ).data,
            },
            status=status.HTTP_200_OK,
        )


class TestEmailNotificationView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        recipient_email = (getattr(request.user, "email", "") or "").strip()
        if not recipient_email:
            return Response(
                {"detail": "No email address is configured on this account."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        title = str(
            request.data.get("title") or "Smart Auto Care Test Email"
        ).strip()
        message = str(
            request.data.get("message")
            or "Email notifications are configured and working."
        ).strip()

        notification = create_notification(
            recipient=request.user,
            notification_type=Notification.NotificationType.SYSTEM,
            title=title[:200],
            message=message,
            send_push=False,
            send_email=False,
        )

        sent = send_email_for_notification(notification.id)

        return Response(
            {
                "sent": sent,
                "recipient": recipient_email,
                "notification": NotificationSerializer(notification).data,
            },
            status=status.HTTP_200_OK,
        )
