
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Notification, DeviceToken
from .serializers import (
    NotificationSerializer,
    DeviceTokenRegistrationSerializer,
    DeviceTokenResponseSerializer,
)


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
                        return Response(
                            {
                                "detail": (
                                    "This device token is already "
                                    "registered to another account."
                                )
                            },
                            status=status.HTTP_409_CONFLICT,
                        )

                    device_token.platform = platform
                    device_token.is_active = True
                    device_token.save(
                        update_fields=[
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
