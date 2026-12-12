
from django.db import transaction

from .models import Notification
from .push import dispatch_push_for_notification


def create_notification(
    *,
    recipient,
    notification_type=Notification.NotificationType.SYSTEM,
    title,
    message,
    related_url="",
    send_push=True,
):
    """
    Create an in-app notification for a user and schedule push delivery
    after the enclosing database transaction commits.

    Call this function inside the business operation's database
    transaction whenever the notification must be atomic with that
    operation.
    """
    if recipient is None:
        raise ValueError("A notification recipient is required.")

    if not title or not title.strip():
        raise ValueError("A notification title is required.")

    if not message or not message.strip():
        raise ValueError("A notification message is required.")

    notification = Notification.objects.create(
        recipient=recipient,
        notification_type=notification_type,
        title=title.strip(),
        message=message.strip(),
        related_url=related_url.strip(),
    )

    if send_push:
        notification_id = notification.id
        transaction.on_commit(
            lambda: dispatch_push_for_notification(notification_id)
        )

    return notification
