import logging

from django.conf import settings
from django.core.mail import send_mail

from .models import Notification

logger = logging.getLogger(__name__)


def is_email_notifications_enabled():
    return bool(getattr(settings, "EMAIL_NOTIFICATIONS_ENABLED", True))


def send_email_for_notification(notification_id):
    """
    Send a plain-text email for a persisted Notification.
    Always isolates transport errors so SMTP failures never disrupt
    API responses or roll back database transactions.
    """
    if not is_email_notifications_enabled():
        return False

    notification = (
        Notification.objects.select_related("recipient")
        .filter(pk=notification_id)
        .first()
    )
    if notification is None:
        return False

    recipient = notification.recipient
    recipient_email = (getattr(recipient, "email", "") or "").strip()
    if not recipient_email:
        return False

    subject = f"[Smart Auto Care] {notification.title}"
    body_lines = [
        f"Hello {recipient.get_full_name() or recipient.username},",
        "",
        notification.message,
    ]
    if notification.related_url:
        body_lines.extend(["", f"Reference: {notification.related_url}"])
    body_lines.extend(["", "— Smart Auto Care"])

    try:
        sent_count = send_mail(
            subject=subject,
            message="\n".join(body_lines),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[recipient_email],
            fail_silently=False,
        )
        return sent_count > 0
    except Exception as exc:
        logger.warning(
            "Email notification failed for notification=%s recipient=%s: %s",
            notification.id,
            recipient_email,
            exc,
        )
        return False


def send_mechanic_invitation_email(
    *,
    recipient_email,
    workshop_name,
    branch_name,
    invited_by_name,
    acceptance_token,
    expires_at,
):
    """
    Send an invitation email containing the acceptance token so an invited
    mechanic can join or register cleanly. Isolates SMTP errors.
    """
    if not is_email_notifications_enabled():
        return False

    email = (recipient_email or "").strip()
    if not email:
        return False

    subject = f"[Smart Auto Care] Invitation to join {workshop_name}"
    body = "\n".join(
        [
            "Hello,",
            "",
            f"{invited_by_name} has invited you to join {workshop_name} ({branch_name}) as a mechanic on Smart Auto Care.",
            "",
            f"Invitation Token: {acceptance_token}",
            f"Expires At: {expires_at.isoformat() if hasattr(expires_at, 'isoformat') else expires_at}",
            "",
            "Use this token in Smart Auto Care to accept the invitation.",
            "",
            "— Smart Auto Care",
        ]
    )

    try:
        sent_count = send_mail(
            subject=subject,
            message=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
            fail_silently=False,
        )
        return sent_count > 0
    except Exception as exc:
        logger.warning(
            "Mechanic invitation email failed for %s: %s",
            email,
            exc,
        )
        return False


def send_branch_manager_invitation_email(
    *,
    recipient_email,
    workshop_name,
    branch_name,
    invited_by_name,
    acceptance_token,
    expires_at,
):
    """
    Send an invitation email containing the unique invitation token/link so an
    invited Branch Manager can sign in or register cleanly. Isolates SMTP errors.
    """
    if not is_email_notifications_enabled():
        return False

    email = (recipient_email or "").strip()
    if not email:
        return False

    subject = (
        f"[Smart Auto Care] Branch Manager Invitation — {workshop_name} ({branch_name})"
    )
    expires_str = (
        expires_at.isoformat() if hasattr(expires_at, "isoformat") else str(expires_at)
    )
    body = "\n".join(
        [
            "Hello,",
            "",
            (
                f"{invited_by_name} has invited you to manage {branch_name} "
                f"at {workshop_name} as a Branch Manager on Smart Auto Care."
            ),
            "",
            f"Invitation Token: {acceptance_token}",
            f"Invitation Path: /branch-manager-invite/{acceptance_token}/",
            f"Expires At: {expires_str}",
            "",
            (
                "Open the invitation link on the Smart Auto Care website or mobile app "
                "using this invited email address to sign in or create your account. "
                "Your request will then be forwarded for Admin approval."
            ),
            "",
            "— Smart Auto Care",
        ]
    )

    try:
        sent_count = send_mail(
            subject=subject,
            message=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
            fail_silently=False,
        )
        return sent_count > 0
    except Exception as exc:
        logger.warning(
            "Branch manager invitation email failed for %s: %s",
            email,
            exc,
        )
        return False
