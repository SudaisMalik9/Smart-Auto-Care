from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from .async_dispatcher import submit_background_task
from .email import send_email_for_notification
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
    send_email=True,
    allow_duplicate=False,
    dedupe_window_seconds=10,
):
    """
    Create an in-app notification for a user and schedule asynchronous push
    and email delivery after the enclosing database transaction commits.

    Deduplicates identical notifications sent to the same recipient within
    `dedupe_window_seconds` unless `allow_duplicate=True`.
    """
    if recipient is None:
        raise ValueError("A notification recipient is required.")

    if not title or not title.strip():
        raise ValueError("A notification title is required.")

    if not message or not message.strip():
        raise ValueError("A notification message is required.")

    cleaned_title = title.strip()
    cleaned_message = message.strip()
    cleaned_url = (related_url or "").strip()

    if not allow_duplicate and dedupe_window_seconds > 0:
        cutoff = timezone.now() - timedelta(seconds=dedupe_window_seconds)
        existing = (
            Notification.objects.filter(
                recipient=recipient,
                notification_type=notification_type,
                title=cleaned_title,
                message=cleaned_message,
                related_url=cleaned_url,
                created_at__gte=cutoff,
            )
            .order_by("-created_at")
            .first()
        )
        if existing is not None:
            return existing

    notification = Notification.objects.create(
        recipient=recipient,
        notification_type=notification_type,
        title=cleaned_title,
        message=cleaned_message,
        related_url=cleaned_url,
    )

    if send_push or send_email:
        notification_id = notification.id

        def _deliver():
            if send_push:
                dispatch_push_for_notification(notification_id)
            if send_email:
                send_email_for_notification(notification_id)

        transaction.on_commit(
            lambda: submit_background_task(
                _deliver,
                task_name=f"notification_{notification_id}",
            )
        )

    return notification
