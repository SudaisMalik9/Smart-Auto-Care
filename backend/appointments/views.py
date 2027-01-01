
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsCustomer
from notifications.models import Notification
from notifications.services import create_notification
from staff.models import BranchStaff
from workshops.access import (
    can_manage_branch as can_user_manage_branch,
    managed_branches_for_user,
)
from workshops.models import WorkshopBranch

from .models import (
    Appointment,
    AppointmentAlternative,
    AppointmentStatusHistory,
)
from .serializers import (
    AppointmentCreateSerializer,
    AppointmentSerializer,
    AppointmentAlternativeSerializer,
    AppointmentAlternativeCreateSerializer,
    AppointmentDecisionSerializer,
    AppointmentScheduleSerializer,
    AppointmentMechanicAssignmentSerializer,
    AppointmentAlternativeResponseSerializer,
)


def owner_branches(user):
    return WorkshopBranch.objects.filter(
        workshop__owner=user,
        workshop__is_active=True,
        is_active=True,
    )


def staff_branches(user, include_mechanics=True):
    queryset = BranchStaff.objects.filter(
        user=user,
        is_active=True,
        branch__is_active=True,
        branch__workshop__is_active=True,
    )

    if not include_mechanics:
        queryset = queryset.exclude(
            position=BranchStaff.Position.MECHANIC
        )

    return WorkshopBranch.objects.filter(
        pk__in=queryset.values("branch_id")
    )


def appointment_queryset():
    return Appointment.objects.select_related(
        "customer__user",
        "vehicle",
        "branch__workshop",
        "service",
        "assigned_mechanic__user",
    ).prefetch_related(
        "alternatives__proposed_by",
        "status_history__changed_by",
    )


def can_manage_workshop_appointment(user, appointment):
    """
    ADMIN, the owning Workshop Owner, assigned Branch Manager, or active
    non-mechanic staff assigned to the appointment's branch.
    """
    return can_user_manage_branch(user, appointment.branch)


def can_manage_appointment(user, appointment):
    """
    Workshop managers, authorized branch staff, or the active
    mechanic assigned to this specific appointment.
    """

    if can_manage_workshop_appointment(user, appointment):
        return True

    if user.role == User.Role.MECHANIC:
        return (
            appointment.assigned_mechanic is not None
            and appointment.assigned_mechanic.user_id == user.id
            and appointment.assigned_mechanic.is_active
        )

    return False


def can_view_appointment(user, appointment):
    if (
        user.role == User.Role.CUSTOMER
        and hasattr(user, "customer_profile")
        and appointment.customer_id == user.customer_profile.id
    ):
        return True

    return can_manage_appointment(user, appointment)


def record_status_change(
    appointment,
    previous_status,
    new_status,
    user,
    note="",
):
    AppointmentStatusHistory.objects.create(
        appointment=appointment,
        previous_status=previous_status,
        new_status=new_status,
        changed_by=user,
        note=note,
    )


def get_appointment_for_user(user, appointment_id):
    appointment = get_object_or_404(
        appointment_queryset(),
        pk=appointment_id,
    )

    if not can_view_appointment(user, appointment):
        raise PermissionDenied(
            "You do not have permission to access this appointment."
        )

    return appointment


class AppointmentListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        queryset = appointment_queryset()

        if user.role == User.Role.CUSTOMER:
            has_customer_profile = hasattr(
                user,
                "customer_profile",
            )

            customer_branches = staff_branches(
                user,
                include_mechanics=False,
            )

            if has_customer_profile:
                queryset = queryset.filter(
                    Q(customer=user.customer_profile)
                    | Q(branch__in=customer_branches)
                )

            elif customer_branches.exists():
                queryset = queryset.filter(
                    branch__in=customer_branches
                )

            else:
                return Response(
                    {"detail": "Customer profile not found."},
                    status=status.HTTP_404_NOT_FOUND,
                )

        elif user.role == User.Role.WORKSHOP_OWNER:
            queryset = queryset.filter(
                branch__in=owner_branches(user)
            )

        elif user.role == User.Role.BRANCH_MANAGER:
            queryset = queryset.filter(
                branch__in=managed_branches_for_user(user)
            )

        elif user.role == User.Role.MECHANIC:
            queryset = queryset.filter(
                assigned_mechanic__user=user,
                assigned_mechanic__is_active=True,
            )

        elif user.role == User.Role.ADMIN:
            pass

        else:
            queryset = queryset.filter(
                branch__in=staff_branches(
                    user,
                    include_mechanics=False,
                )
            )

        branch_id = request.query_params.get("branch")
        status_filter = request.query_params.get("status")

        if branch_id:
            if not str(branch_id).isdigit():
                raise ValidationError(
                    {"branch": "Branch ID must be a valid integer."}
                )
            queryset = queryset.filter(branch_id=int(branch_id))

        if status_filter:
            valid_statuses = Appointment.Status.values

            if status_filter not in valid_statuses:
                raise ValidationError(
                    {"status": "Invalid appointment status."}
                )

            queryset = queryset.filter(status=status_filter)

        return Response(
            AppointmentSerializer(queryset, many=True).data
        )

    @transaction.atomic
    def post(self, request):
        if request.user.role != User.Role.CUSTOMER:
            raise PermissionDenied(
                "Only customers can create appointments."
            )

        if not hasattr(request.user, "customer_profile"):
            return Response(
                {"detail": "Customer profile not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = AppointmentCreateSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)

        appointment = serializer.save(
            customer=request.user.customer_profile
        )

        AppointmentStatusHistory.objects.create(
            appointment=appointment,
            previous_status="",
            new_status=Appointment.Status.PENDING,
            changed_by=request.user,
            note="Appointment requested by customer.",
        )

        create_notification(
            recipient=appointment.branch.workshop.owner,
            notification_type=Notification.NotificationType.APPOINTMENT,
            title="New appointment requested",
            message=(
                f"A new appointment has been requested by "
                f"{appointment.customer.user.username}."
            ),
            related_url=f"/appointments/{appointment.id}",
            send_push=True,
            send_email=True,
        )

        if (
            appointment.branch.manager_id
            and appointment.branch.manager_id
            != appointment.branch.workshop.owner_id
            and appointment.branch.manager.is_active
        ):
            create_notification(
                recipient=appointment.branch.manager,
                notification_type=Notification.NotificationType.APPOINTMENT,
                title="New appointment requested",
                message=(
                    f"A new appointment has been requested by "
                    f"{appointment.customer.user.username} for "
                    f"{appointment.branch.name}."
                ),
                related_url=f"/appointments/{appointment.id}",
                send_push=True,
                send_email=True,
            )

        return Response(
            AppointmentSerializer(appointment).data,
            status=status.HTTP_201_CREATED,
        )


class AppointmentDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, appointment_id):
        appointment = get_appointment_for_user(
            request.user,
            appointment_id,
        )

        return Response(
            AppointmentSerializer(appointment).data
        )


class AppointmentConfirmView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, appointment_id):
        appointment = get_object_or_404(
            appointment_queryset().select_for_update(of=("self",)),
            pk=appointment_id,
        )

        if not can_manage_workshop_appointment(
            request.user,
            appointment,
        ):
            raise PermissionDenied(
                "You cannot confirm appointments for this branch."
            )

        if appointment.status != Appointment.Status.PENDING:
            raise ValidationError(
                "Only pending appointments can be confirmed."
            )

        serializer = AppointmentScheduleSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)

        scheduled_datetime = serializer.validated_data[
            "scheduled_datetime"
        ]

        if scheduled_datetime <= timezone.now():
            raise ValidationError(
                {
                    "scheduled_datetime":
                    "Choose a future date and time."
                }
            )

        previous_status = appointment.status
        appointment.scheduled_datetime = scheduled_datetime
        appointment.status = Appointment.Status.CONFIRMED

        appointment.save(
            update_fields=[
                "scheduled_datetime",
                "status",
                "updated_at",
            ]
        )

        record_status_change(
            appointment,
            previous_status,
            appointment.status,
            request.user,
            "Appointment confirmed by workshop.",
        )

        create_notification(
            recipient=appointment.customer.user,
            notification_type=Notification.NotificationType.APPOINTMENT,
            title="Appointment confirmed",
            message=(
                f"Your appointment at "
                f"{appointment.branch.workshop.name} has been confirmed."
            ),
            related_url=f"/appointments/{appointment.id}",
        )

        return Response(
            AppointmentSerializer(appointment).data
        )


class AppointmentRejectView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, appointment_id):
        appointment = get_object_or_404(
            appointment_queryset().select_for_update(of=("self",)),
            pk=appointment_id,
        )

        if not can_manage_workshop_appointment(
            request.user,
            appointment,
        ):
            raise PermissionDenied(
                "You cannot reject appointments for this branch."
            )

        if appointment.status != Appointment.Status.PENDING:
            raise ValidationError(
                "Only pending appointments can be rejected."
            )

        serializer = AppointmentDecisionSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)

        reason = serializer.validated_data.get(
            "reason",
            "",
        ).strip()

        if not reason:
            raise ValidationError(
                {"reason": "A rejection reason is required."}
            )

        previous_status = appointment.status
        appointment.status = Appointment.Status.REJECTED
        appointment.rejection_reason = reason

        appointment.save(
            update_fields=[
                "status",
                "rejection_reason",
                "updated_at",
            ]
        )

        record_status_change(
            appointment,
            previous_status,
            appointment.status,
            request.user,
            reason,
        )

        create_notification(
            recipient=appointment.customer.user,
            notification_type=Notification.NotificationType.APPOINTMENT,
            title="Appointment rejected",
            message=f"Your appointment request was rejected. Reason: {reason}",
            related_url=f"/appointments/{appointment.id}",
        )

        return Response(
            AppointmentSerializer(appointment).data
        )


class AppointmentCancelView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, appointment_id):
        appointment = get_object_or_404(
            appointment_queryset().select_for_update(of=("self",)),
            pk=appointment_id,
        )

        is_customer_owner = (
            request.user.role == User.Role.CUSTOMER
            and hasattr(request.user, "customer_profile")
            and appointment.customer_id == request.user.customer_profile.id
        )

        if not is_customer_owner and not can_manage_workshop_appointment(
            request.user,
            appointment,
        ):
            raise PermissionDenied(
                "You cannot cancel this appointment."
            )

        if appointment.status not in [
            Appointment.Status.PENDING,
            Appointment.Status.CONFIRMED,
            Appointment.Status.ALTERNATIVE_PROPOSED,
            Appointment.Status.CUSTOMER_RESPONSE_REQUIRED,
        ]:
            raise ValidationError(
                "This appointment cannot be cancelled."
            )

        serializer = AppointmentDecisionSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)

        reason = serializer.validated_data.get(
            "reason",
            "",
        ).strip()

        previous_status = appointment.status
        appointment.status = Appointment.Status.CANCELLED
        appointment.cancellation_reason = reason

        appointment.save(
            update_fields=[
                "status",
                "cancellation_reason",
                "updated_at",
            ]
        )

        record_status_change(
            appointment,
            previous_status,
            appointment.status,
            request.user,
            reason or "Appointment cancelled.",
        )

        AppointmentAlternative.objects.filter(
            appointment=appointment,
            response_status=(
                AppointmentAlternative.ResponseStatus.PENDING
            ),
        ).update(
            response_status=(
                AppointmentAlternative.ResponseStatus.WITHDRAWN
            )
        )

        owner = appointment.branch.workshop.owner
        manager = (
            appointment.branch.manager
            if (
                appointment.branch.manager_id
                and appointment.branch.manager_id != owner.id
                and appointment.branch.manager.is_active
            )
            else None
        )
        customer_user = appointment.customer.user

        if is_customer_owner:
            workshop_message = (
                f"The customer cancelled appointment #{appointment.id}. "
                f"Reason: {reason or 'No reason provided.'}"
            )
            create_notification(
                recipient=owner,
                notification_type=Notification.NotificationType.APPOINTMENT,
                title="Appointment cancelled",
                message=workshop_message,
                related_url=f"/appointments/{appointment.id}",
                send_push=True,
                send_email=True,
            )
            if manager is not None:
                create_notification(
                    recipient=manager,
                    notification_type=Notification.NotificationType.APPOINTMENT,
                    title="Appointment cancelled",
                    message=workshop_message,
                    related_url=f"/appointments/{appointment.id}",
                    send_push=True,
                    send_email=True,
                )
            create_notification(
                recipient=customer_user,
                notification_type=Notification.NotificationType.APPOINTMENT,
                title="Appointment cancellation confirmed",
                message=(
                    f"Your appointment #{appointment.id} at "
                    f"{appointment.branch.workshop.name} ({appointment.branch.name}) "
                    f"has been cancelled."
                ),
                related_url=f"/appointments/{appointment.id}",
                send_push=True,
                send_email=True,
            )
        else:
            create_notification(
                recipient=customer_user,
                notification_type=Notification.NotificationType.APPOINTMENT,
                title="Appointment cancelled",
                message=(
                    f"Your appointment was cancelled by the workshop. "
                    f"Reason: {reason or 'No reason provided.'}"
                ),
                related_url=f"/appointments/{appointment.id}",
                send_push=True,
                send_email=True,
            )
            if request.user.id != owner.id:
                create_notification(
                    recipient=owner,
                    notification_type=Notification.NotificationType.APPOINTMENT,
                    title="Appointment cancelled",
                    message=(
                        f"Appointment #{appointment.id} at "
                        f"{appointment.branch.name} was cancelled by "
                        f"{request.user.username}."
                    ),
                    related_url=f"/appointments/{appointment.id}",
                    send_push=True,
                    send_email=True,
                )
            if manager is not None and request.user.id != manager.id:
                create_notification(
                    recipient=manager,
                    notification_type=Notification.NotificationType.APPOINTMENT,
                    title="Appointment cancelled",
                    message=(
                        f"Appointment #{appointment.id} at "
                        f"{appointment.branch.name} was cancelled by "
                        f"{request.user.username}."
                    ),
                    related_url=f"/appointments/{appointment.id}",
                    send_push=True,
                    send_email=True,
                )

        return Response(
            AppointmentSerializer(appointment).data
        )


class AppointmentAlternativeListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, appointment_id):
        appointment = get_appointment_for_user(
            request.user,
            appointment_id,
        )

        alternatives = appointment.alternatives.select_related(
            "proposed_by"
        )

        return Response(
            AppointmentAlternativeSerializer(
                alternatives,
                many=True,
            ).data
        )

    @transaction.atomic
    def post(self, request, appointment_id):
        appointment = get_object_or_404(
            appointment_queryset().select_for_update(of=("self",)),
            pk=appointment_id,
        )

        if not can_manage_workshop_appointment(
            request.user,
            appointment,
        ):
            raise PermissionDenied(
                "You cannot propose alternative times for this appointment."
            )

        serializer = AppointmentAlternativeCreateSerializer(
            data=request.data,
            context={"appointment": appointment},
        )
        serializer.is_valid(raise_exception=True)

        proposed_datetime = serializer.validated_data[
            "proposed_datetime"
        ]

        if proposed_datetime <= timezone.now():
            raise ValidationError(
                {
                    "proposed_datetime":
                    "Choose a future date and time."
                }
            )

        AppointmentAlternative.objects.filter(
            appointment=appointment,
            response_status=(
                AppointmentAlternative.ResponseStatus.PENDING
            ),
        ).update(
            response_status=(
                AppointmentAlternative.ResponseStatus.WITHDRAWN
            )
        )

        alternative = AppointmentAlternative.objects.create(
            appointment=appointment,
            proposed_datetime=proposed_datetime,
            proposed_by=request.user,
        )

        previous_status = appointment.status
        appointment.status = (
            Appointment.Status.CUSTOMER_RESPONSE_REQUIRED
        )

        appointment.save(
            update_fields=["status", "updated_at"]
        )

        record_status_change(
            appointment,
            previous_status,
            appointment.status,
            request.user,
            "Workshop proposed an alternative appointment time.",
        )

        create_notification(
            recipient=appointment.customer.user,
            notification_type=Notification.NotificationType.APPOINTMENT,
            title="Alternative appointment time proposed",
            message=(
                "The workshop has proposed an alternative time "
                "for your appointment. Please review and respond."
            ),
            related_url=f"/appointments/{appointment.id}",
        )

        return Response(
            AppointmentAlternativeSerializer(alternative).data,
            status=status.HTTP_201_CREATED,
        )


class AppointmentAlternativeRespondView(APIView):
    permission_classes = [IsAuthenticated, IsCustomer]

    @transaction.atomic
    def post(self, request, appointment_id, alternative_id):
        appointment = get_object_or_404(
            appointment_queryset().select_for_update(of=("self",)),
            pk=appointment_id,
            customer__user=request.user,
        )

        if appointment.status != (
            Appointment.Status.CUSTOMER_RESPONSE_REQUIRED
        ):
            raise ValidationError(
                "This appointment is not awaiting a customer response."
            )

        alternative = get_object_or_404(
            AppointmentAlternative.objects.select_for_update(),
            pk=alternative_id,
            appointment=appointment,
            response_status=(
                AppointmentAlternative.ResponseStatus.PENDING
            ),
        )

        serializer = AppointmentAlternativeResponseSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)

        decision = serializer.validated_data["decision"]
        note = serializer.validated_data.get("note", "").strip()

        previous_status = appointment.status

        if decision == "ACCEPT":
            alternative.response_status = (
                AppointmentAlternative.ResponseStatus.ACCEPTED
            )
            appointment.scheduled_datetime = (
                alternative.proposed_datetime
            )
            appointment.status = Appointment.Status.CONFIRMED
            notification_title = "Alternative time accepted"
            notification_message = (
                f"The customer accepted the alternative time "
                f"for appointment #{appointment.id}."
            )

        else:
            alternative.response_status = (
                AppointmentAlternative.ResponseStatus.DECLINED
            )
            appointment.status = Appointment.Status.PENDING
            notification_title = "Alternative time declined"
            notification_message = (
                f"The customer declined the alternative time "
                f"for appointment #{appointment.id}."
            )

        alternative.customer_response_note = note
        alternative.responded_at = timezone.now()

        alternative.save(
            update_fields=[
                "response_status",
                "customer_response_note",
                "responded_at",
            ]
        )

        appointment.save(
            update_fields=[
                "scheduled_datetime",
                "status",
                "updated_at",
            ]
        )

        decision_verb = (
            "accepted"
            if decision == "ACCEPT"
            else "declined"
        )
        record_status_change(
            appointment,
            previous_status,
            appointment.status,
            request.user,
            note or f"Customer {decision_verb} proposed time.",
        )

        create_notification(
            recipient=appointment.branch.workshop.owner,
            notification_type=Notification.NotificationType.APPOINTMENT,
            title=notification_title,
            message=notification_message,
            related_url=f"/appointments/{appointment.id}",
            send_push=True,
            send_email=True,
        )

        if (
            appointment.branch.manager_id
            and appointment.branch.manager_id
            != appointment.branch.workshop.owner_id
            and appointment.branch.manager.is_active
        ):
            create_notification(
                recipient=appointment.branch.manager,
                notification_type=Notification.NotificationType.APPOINTMENT,
                title=notification_title,
                message=notification_message,
                related_url=f"/appointments/{appointment.id}",
                send_push=True,
                send_email=True,
            )

        return Response(
            AppointmentSerializer(appointment).data
        )


class AppointmentMechanicAssignmentView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, appointment_id):
        appointment = get_object_or_404(
            appointment_queryset().select_for_update(of=("self",)),
            pk=appointment_id,
        )

        if not can_manage_workshop_appointment(
            request.user,
            appointment,
        ):
            raise PermissionDenied(
                "Only workshop management or authorized branch staff can assign mechanics."
            )

        if appointment.status not in [
            Appointment.Status.CONFIRMED,
            Appointment.Status.IN_PROGRESS,
        ]:
            raise ValidationError(
                "A mechanic can only be assigned to a confirmed or active appointment."
            )

        serializer = AppointmentMechanicAssignmentSerializer(
            data=request.data,
            context={"appointment": appointment},
        )
        serializer.is_valid(raise_exception=True)

        mechanic = serializer.validated_data["mechanic_id"]
        previous_mechanic_id = appointment.assigned_mechanic_id

        appointment.assigned_mechanic = mechanic

        appointment.save(
            update_fields=["assigned_mechanic", "updated_at"]
        )

        if previous_mechanic_id != mechanic.id:
            create_notification(
                recipient=mechanic.user,
                notification_type=(
                    Notification.NotificationType.MECHANIC_ASSIGNMENT
                ),
                title="Appointment assigned",
                message=(
                    f"You have been assigned appointment "
                    f"#{appointment.id}."
                ),
                related_url=f"/appointments/{appointment.id}",
            )

        return Response(
            AppointmentSerializer(appointment).data
        )


class AppointmentStartView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, appointment_id):
        appointment = get_object_or_404(
            appointment_queryset().select_for_update(of=("self",)),
            pk=appointment_id,
        )

        if not can_manage_appointment(request.user, appointment):
            raise PermissionDenied(
                "You cannot start work on this appointment."
            )

        if appointment.status != Appointment.Status.CONFIRMED:
            raise ValidationError(
                "Only confirmed appointments can be started."
            )

        previous_status = appointment.status
        appointment.status = Appointment.Status.IN_PROGRESS

        appointment.save(
            update_fields=["status", "updated_at"]
        )

        record_status_change(
            appointment,
            previous_status,
            appointment.status,
            request.user,
            "Appointment work started.",
        )

        create_notification(
            recipient=appointment.customer.user,
            notification_type=Notification.NotificationType.APPOINTMENT,
            title="Work started",
            message=(
                f"Work on your appointment at "
                f"{appointment.branch.workshop.name} has started."
            ),
            related_url=f"/appointments/{appointment.id}",
        )

        return Response(
            AppointmentSerializer(appointment).data
        )


class AppointmentCompleteView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, appointment_id):
        appointment = get_object_or_404(
            appointment_queryset().select_for_update(of=("self",)),
            pk=appointment_id,
        )

        if not can_manage_appointment(request.user, appointment):
            raise PermissionDenied(
                "You cannot complete this appointment."
            )

        if appointment.status != Appointment.Status.IN_PROGRESS:
            raise ValidationError(
                "Only in-progress appointments can be completed."
            )

        previous_status = appointment.status
        appointment.status = Appointment.Status.COMPLETED

        appointment.save(
            update_fields=["status", "updated_at"]
        )

        record_status_change(
            appointment,
            previous_status,
            appointment.status,
            request.user,
            "Appointment completed.",
        )

        create_notification(
            recipient=appointment.customer.user,
            notification_type=Notification.NotificationType.APPOINTMENT,
            title="Appointment completed",
            message=(
                f"Your appointment at "
                f"{appointment.branch.workshop.name} has been completed."
            ),
            related_url=f"/appointments/{appointment.id}",
        )

        return Response(
            AppointmentSerializer(appointment).data
        )
