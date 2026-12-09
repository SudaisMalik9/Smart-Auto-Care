
from .models import Notification


def create_notification(
    *,
    recipient,
    notification_type=Notification.NotificationType.SYSTEM,
    title,
    message,
    related_url="",
):
    """
    Create an in-app notification for a user.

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

    return Notification.objects.create(
        recipient=recipient,
        notification_type=notification_type,
        title=title.strip(),
        message=message.strip(),
        related_url=related_url.strip(),
    )
