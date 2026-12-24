from django.utils import timezone

from notifications.models import Notification
from notifications.services import create_notification

from .models import MaintenanceReminder


DATE_WARNING_DAYS = 7


def evaluate_reminder(reminder, current_mileage=None, today=None, notify=True):
    """
    Evaluate a single MaintenanceReminder against the vehicle's current mileage
    and today's date, updating its status and sending a deduplicated
    MAINTENANCE_REMINDER notification when it becomes DUE or OVERDUE.

    Returns (reminder, status_changed, notified).
    """
    if reminder.status in (
        MaintenanceReminder.Status.COMPLETED,
        MaintenanceReminder.Status.DISMISSED,
    ):
        return reminder, False, False

    mileage = (
        current_mileage
        if current_mileage is not None
        else reminder.vehicle.current_mileage
    )
    today = today or timezone.localdate()

    is_overdue = False
    is_due = False

    if reminder.due_mileage is not None:
        if mileage >= reminder.due_mileage:
            is_overdue = True
        elif mileage >= max(reminder.due_mileage - reminder.warning_threshold_km, 0):
            is_due = True

    if reminder.due_date is not None:
        days_left = (reminder.due_date - today).days
        if days_left <= 0:
            is_overdue = True
        elif days_left <= DATE_WARNING_DAYS:
            is_due = True

    if is_overdue:
        new_status = MaintenanceReminder.Status.OVERDUE
    elif is_due:
        new_status = MaintenanceReminder.Status.DUE
    else:
        new_status = MaintenanceReminder.Status.ACTIVE

    status_changed = reminder.status != new_status
    notified = False
    update_fields = []

    if status_changed:
        reminder.status = new_status
        update_fields.append("status")

    if (
        notify
        and new_status
        in (
            MaintenanceReminder.Status.DUE,
            MaintenanceReminder.Status.OVERDUE,
        )
        and reminder.last_notified_status != new_status
    ):
        vehicle_label = str(reminder.vehicle)
        if new_status == MaintenanceReminder.Status.OVERDUE:
            title = f"Maintenance overdue: {reminder.title}"
            detail_parts = []
            if reminder.due_mileage is not None and mileage >= reminder.due_mileage:
                detail_parts.append(
                    f"due at {reminder.due_mileage:,} km (current: {mileage:,} km)"
                )
            if reminder.due_date is not None and reminder.due_date <= today:
                detail_parts.append(f"due date {reminder.due_date.isoformat()}")
            detail = " / ".join(detail_parts) or "service threshold reached"
            message = (
                f"{reminder.title} for your {vehicle_label} is overdue ({detail}). "
                "Please book a workshop appointment."
            )
        else:
            title = f"Maintenance due soon: {reminder.title}"
            detail_parts = []
            if reminder.due_mileage is not None:
                remaining = max(reminder.due_mileage - mileage, 0)
                detail_parts.append(
                    f"{remaining:,} km remaining until {reminder.due_mileage:,} km"
                )
            if reminder.due_date is not None:
                detail_parts.append(f"due date {reminder.due_date.isoformat()}")
            detail = " / ".join(detail_parts) or "upcoming service"
            message = (
                f"{reminder.title} for your {vehicle_label} is due soon ({detail})."
            )

        create_notification(
            recipient=reminder.vehicle.customer.user,
            notification_type=Notification.NotificationType.MAINTENANCE_REMINDER,
            title=title,
            message=message,
            related_url=f"/customers/reminders/{reminder.id}/",
        )
        reminder.last_notified_status = new_status
        reminder.last_notified_at = timezone.now()
        update_fields.extend(["last_notified_status", "last_notified_at"])
        notified = True

    if update_fields:
        update_fields.append("updated_at")
        reminder.save(update_fields=update_fields)

    return reminder, status_changed, notified


def evaluate_vehicle_reminders(vehicle, notify=True):
    """Evaluate all open reminders for a single CustomerVehicle."""
    reminders = (
        MaintenanceReminder.objects.select_related(
            "vehicle", "vehicle__customer", "vehicle__customer__user"
        )
        .filter(vehicle=vehicle)
        .exclude(
            status__in=[
                MaintenanceReminder.Status.COMPLETED,
                MaintenanceReminder.Status.DISMISSED,
            ]
        )
    )
    results = []
    for reminder in reminders:
        results.append(
            evaluate_reminder(
                reminder,
                current_mileage=vehicle.current_mileage,
                notify=notify,
            )
        )
    return results


def evaluate_customer_reminders(customer_profile, vehicle=None, notify=True):
    """Evaluate all open reminders across a customer's active vehicles."""
    queryset = (
        MaintenanceReminder.objects.select_related(
            "vehicle", "vehicle__customer", "vehicle__customer__user"
        )
        .filter(
            vehicle__customer=customer_profile,
            vehicle__is_active=True,
        )
        .exclude(
            status__in=[
                MaintenanceReminder.Status.COMPLETED,
                MaintenanceReminder.Status.DISMISSED,
            ]
        )
    )
    if vehicle is not None:
        queryset = queryset.filter(vehicle=vehicle)

    results = []
    for reminder in queryset:
        results.append(
            evaluate_reminder(
                reminder,
                current_mileage=reminder.vehicle.current_mileage,
                notify=notify,
            )
        )
    return results
