
from django.urls import path

from .views import (
    NotificationListView,
    NotificationDetailView,
    UnreadNotificationCountView,
    MarkNotificationReadView,
    MarkAllNotificationsReadView,
    DeviceTokenRegistrationView,
    PushDeliveryLogListView,
    TestPushNotificationView,
    TestEmailNotificationView,
)


urlpatterns = [
    path(
        "",
        NotificationListView.as_view(),
        name="notification-list",
    ),
    path(
        "unread-count/",
        UnreadNotificationCountView.as_view(),
        name="notification-unread-count",
    ),
    path(
        "read-all/",
        MarkAllNotificationsReadView.as_view(),
        name="notification-read-all",
    ),
    path(
        "devices/",
        DeviceTokenRegistrationView.as_view(),
        name="device-token-registration",
    ),
    path(
        "devices/test-push/",
        TestPushNotificationView.as_view(),
        name="device-test-push",
    ),
    path(
        "test-email/",
        TestEmailNotificationView.as_view(),
        name="notification-test-email",
    ),
    path(
        "deliveries/",
        PushDeliveryLogListView.as_view(),
        name="push-delivery-list",
    ),
    path(
        "<int:pk>/read/",
        MarkNotificationReadView.as_view(),
        name="notification-mark-read",
    ),
    path(
        "<int:pk>/",
        NotificationDetailView.as_view(),
        name="notification-detail",
    ),
]
