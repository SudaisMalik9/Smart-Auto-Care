import logging

from django.conf import settings
from django.core.mail import send_mail

from .async_dispatcher import run_with_retries, submit_background_task
from .models import Notification

logger = logging.getLogger(__name__)


def is_email_notifications_enabled():
    return bool(getattr(settings, "EMAIL_NOTIFICATIONS_ENABLED", True))


def _deliver_mail(subject, message, recipient_email, context_label):
    if not is_email_notifications_enabled():
        return False

    email = (recipient_email or "").strip()
    if not email:
        return False

    def _attempt():
        sent_count = send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
            fail_silently=False,
        )
        return sent_count > 0

    try:
        return bool(run_with_retries(_attempt, task_name=context_label))
    except Exception as exc:
        logger.warning("%s failed for %s: %s", context_label, email, exc)
        return False


def schedule_email_task(fn, *args, task_name="email_delivery", **kwargs):
    """Schedule an email sender on the background notification worker."""
    return submit_background_task(fn, *args, task_name=task_name, **kwargs)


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

    return _deliver_mail(
        subject=subject,
        message="\n".join(body_lines),
        recipient_email=recipient_email,
        context_label=f"Email notification {notification.id}",
    )


def send_welcome_email(*, recipient_email, display_name, username):
    """Send a welcome email when a new user registers."""
    subject = "[Smart Auto Care] Welcome to Smart Auto Care"
    body = "\n".join(
        [
            f"Hello {display_name or username},",
            "",
            "Welcome to Smart Auto Care! Your customer account has been created successfully.",
            "",
            f"Username: {username}",
            "",
            "You can now add your vehicles, book services at verified workshops, "
            "track repairs live, and manage your service history in one place.",
            "",
            "— Smart Auto Care",
        ]
    )
    return _deliver_mail(
        subject=subject,
        message=body,
        recipient_email=recipient_email,
        context_label="Welcome email",
    )


def send_password_reset_otp_email(*, recipient_email, display_name, otp_code, expiry_minutes):
    """Send a 6-digit password reset OTP email. Never logs the OTP value."""
    subject = "[Smart Auto Care] Your Password Reset Verification Code"
    body = "\n".join(
        [
            f"Hello {display_name},",
            "",
            "We received a request to reset your Smart Auto Care password.",
            "",
            f"Your 6-digit verification code is: {otp_code}",
            f"This code expires in {expiry_minutes} minutes and can only be used once.",
            "",
            "If you did not request a password reset, you can safely ignore this email.",
            "",
            "— Smart Auto Care",
        ]
    )
    return _deliver_mail(
        subject=subject,
        message=body,
        recipient_email=recipient_email,
        context_label="Password reset OTP email",
    )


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
    return _deliver_mail(
        subject=subject,
        message=body,
        recipient_email=recipient_email,
        context_label="Mechanic invitation email",
    )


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
    return _deliver_mail(
        subject=subject,
        message=body,
        recipient_email=recipient_email,
        context_label="Branch manager invitation email",
    )
