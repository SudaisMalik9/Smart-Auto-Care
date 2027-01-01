
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from appointments.models import Appointment, AppointmentStatusHistory
from customers.models import CustomerProfile
from customers.services import evaluate_vehicle_reminders
from notifications.models import Notification
from notifications.services import create_notification
from staff.models import BranchStaff
from workshops.access import (
    can_manage_branch as can_user_manage_branch,
    managed_branches_for_user,
)

from .models import (
    RepairJob,
    RepairStatusHistory,
    RepairTask,
    VehicleInspection,
    RepairApproval,
)
from .serializers import (
    RepairJobCreateSerializer,
    RepairJobSerializer,
    RepairTaskSerializer,
    VehicleInspectionSerializer,
    RepairApprovalSerializer,
)


def is_admin(user):
    return user.is_authenticated and user.role == User.Role.ADMIN


def is_workshop_owner(user, branch):
    return (
        user.is_authenticated
        and user.role == User.Role.WORKSHOP_OWNER
        and branch.workshop.owner_id == user.id
        and branch.workshop.is_active
        and branch.is_active
    )


def active_branch_staff(user, branch):
    return BranchStaff.objects.filter(
        user=user,
        branch=branch,
        is_active=True,
    )


def can_manage_branch(user, branch):
    return can_user_manage_branch(user, branch)


def can_work_on_job(user, repair_job):
    return (
        repair_job.assigned_mechanic_id is not None
        and repair_job.assigned_mechanic.user_id == user.id
        and repair_job.assigned_mechanic.is_active
    )


def can_view_job(user, repair_job):
    if can_manage_branch(user, repair_job.branch):
        return True

    if can_work_on_job(user, repair_job):
        return True

    if repair_job.customer.user_id == user.id:
        return True

    return RepairTask.objects.filter(
        repair_job=repair_job,
        assigned_mechanic__user=user,
        assigned_mechanic__is_active=True,
    ).exists()


def repair_queryset_for_user(user):
    queryset = RepairJob.objects.select_related(
        "appointment",
        "branch",
        "branch__workshop",
        "customer",
        "customer__user",
        "vehicle",
        "assigned_mechanic",
        "assigned_mechanic__user",
    ).prefetch_related(
        "inspections__inspected_by",
        "tasks",
        "tasks__assigned_mechanic",
        "tasks__assigned_mechanic__user",
        "approvals__inspection",
        "status_history__changed_by",
    )

    if is_admin(user):
        return queryset

    if user.role == User.Role.WORKSHOP_OWNER:
        return queryset.filter(
            branch__workshop__owner=user,
            branch__workshop__is_active=True,
            branch__is_active=True,
        )

    if user.role == User.Role.BRANCH_MANAGER:
        return queryset.filter(
            branch__in=managed_branches_for_user(user)
        ).distinct()

    mechanic_memberships = BranchStaff.objects.filter(
        user=user,
        is_active=True,
        position=BranchStaff.Position.MECHANIC,
    )

    if user.role == User.Role.MECHANIC:
        return queryset.filter(
            Q(assigned_mechanic__in=mechanic_memberships)
            | Q(tasks__assigned_mechanic__in=mechanic_memberships)
        ).distinct()

    branch_memberships = BranchStaff.objects.filter(
        user=user,
        is_active=True,
    ).exclude(position=BranchStaff.Position.MECHANIC)

    customer_profile = CustomerProfile.objects.filter(
        user=user
    ).first()

    if customer_profile:
        return queryset.filter(
            Q(customer=customer_profile)
            | Q(branch__staff_members__in=branch_memberships)
        ).distinct()

    return queryset.filter(
        branch__staff_members__in=branch_memberships
    ).distinct()


def create_customer_notification(
    repair_job,
    title,
    message,
    notification_type=Notification.NotificationType.REPAIR_UPDATE,
    send_email=False,
):
    return create_notification(
        recipient=repair_job.customer.user,
        notification_type=notification_type,
        title=title,
        message=message,
        related_url=f"/repairs/{repair_job.id}",
        send_push=True,
        send_email=send_email,
    )


def record_repair_status(
    repair_job,
    new_status,
    changed_by,
    note="",
):
    previous_status = repair_job.status

    if previous_status == new_status:
        return

    repair_job.status = new_status

    if (
        new_status == RepairJob.Status.IN_PROGRESS
        and repair_job.started_at is None
    ):
        repair_job.started_at = timezone.now()

    if new_status == RepairJob.Status.COMPLETED:
        repair_job.completed_at = timezone.now()

    if new_status != RepairJob.Status.COMPLETED:
        repair_job.completed_at = None

    repair_job.save(
        update_fields=[
            "status",
            "started_at",
            "completed_at",
            "updated_at",
        ]
    )

    RepairStatusHistory.objects.create(
        repair_job=repair_job,
        previous_status=previous_status,
        new_status=new_status,
        changed_by=changed_by,
        note=note,
    )


def notify_workshop_owner(
    repair_job,
    title,
    message,
    notification_type,
    send_email=True,
):
    owner = repair_job.branch.workshop.owner
    primary = create_notification(
        recipient=owner,
        notification_type=notification_type,
        title=title,
        message=message,
        related_url=f"/repairs/{repair_job.id}",
        send_push=True,
        send_email=send_email,
    )
    if (
        repair_job.branch.manager_id
        and repair_job.branch.manager_id != owner.id
        and repair_job.branch.manager.is_active
    ):
        create_notification(
            recipient=repair_job.branch.manager,
            notification_type=notification_type,
            title=title,
            message=message,
            related_url=f"/repairs/{repair_job.id}",
            send_push=True,
            send_email=send_email,
        )
    return primary


class RepairJobListCreateView(APIView):

    def get(self, request):
        queryset = repair_queryset_for_user(request.user)

        branch_id = request.query_params.get("branch")
        status_filter = request.query_params.get("status")

        if branch_id:
            if not str(branch_id).isdigit():
                return Response(
                    {"branch": "Branch ID must be a valid integer."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(branch_id=int(branch_id))

        if status_filter:
            valid_statuses = [
                choice[0] for choice in RepairJob.Status.choices
            ]

            if status_filter not in valid_statuses:
                return Response(
                    {"status": "Invalid repair status."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            queryset = queryset.filter(status=status_filter)

        serializer = RepairJobSerializer(
            queryset.distinct(),
            many=True,
            context={"request": request},
        )
        return Response(serializer.data)

    def post(self, request):
        appointment_id = request.data.get("appointment_id")

        if not appointment_id:
            return Response(
                {"appointment_id": "This field is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            appointment = get_object_or_404(
                Appointment.objects.select_for_update(of=("self",)),
                pk=appointment_id,
            )

            if not can_manage_branch(request.user, appointment.branch):
                return Response(
                    {"detail": "You cannot receive vehicles at this branch."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            serializer = RepairJobCreateSerializer(
                data=request.data,
                context={"request": request},
            )
            serializer.is_valid(raise_exception=True)

            if serializer.validated_data["appointment_id"] != appointment.id:
                return Response(
                    {"appointment_id": "Invalid appointment."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if appointment.status not in (
                Appointment.Status.CONFIRMED,
                Appointment.Status.IN_PROGRESS,
            ):
                return Response(
                    {
                        "detail": (
                            "Only confirmed or in-progress appointments "
                            "can be received for repair."
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if RepairJob.objects.filter(
                appointment=appointment
            ).exists():
                return Response(
                    {"detail": "A repair job already exists for this appointment."},
                    status=status.HTTP_409_CONFLICT,
                )

            data = serializer.validated_data
            mechanic = data.get("assigned_mechanic")

            if mechanic is None:
                mechanic = appointment.assigned_mechanic

            if mechanic and (
                mechanic.branch_id != appointment.branch_id
                or mechanic.position != BranchStaff.Position.MECHANIC
                or not mechanic.is_active
            ):
                return Response(
                    {"assigned_mechanic": "Select an active mechanic from this branch."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            repair_job = RepairJob.objects.create(
                appointment=appointment,
                branch=appointment.branch,
                customer=appointment.customer,
                vehicle=appointment.vehicle,
                assigned_mechanic=mechanic,
                customer_concern=data.get("customer_concern", ""),
                internal_notes=data.get("internal_notes", ""),
            )

            RepairStatusHistory.objects.create(
                repair_job=repair_job,
                previous_status="",
                new_status=repair_job.status,
                changed_by=request.user,
                note="Vehicle received by workshop.",
            )

            if appointment.status == Appointment.Status.CONFIRMED:
                previous_status = appointment.status
                appointment.status = Appointment.Status.IN_PROGRESS
                appointment.save(update_fields=["status", "updated_at"])

                AppointmentStatusHistory.objects.create(
                    appointment=appointment,
                    previous_status=previous_status,
                    new_status=Appointment.Status.IN_PROGRESS,
                    changed_by=request.user,
                    note="Vehicle received and repair job created.",
                )

            create_customer_notification(
                repair_job,
                "Vehicle received",
                (
                    f"Your vehicle has been received by "
                    f"{repair_job.branch.workshop.name}. "
                    f"Repair job #{repair_job.id} has been created."
                ),
            )

            if mechanic:
                create_notification(
                    recipient=mechanic.user,
                    notification_type=Notification.NotificationType.MECHANIC_ASSIGNMENT,
                    title="Repair job assigned",
                    message=f"You have been assigned repair job #{repair_job.id}.",
                    related_url=f"/repairs/{repair_job.id}",
                )

        repair_job = RepairJob.objects.select_related(
            "appointment",
            "branch",
            "branch__workshop",
            "customer",
            "customer__user",
            "vehicle",
            "assigned_mechanic",
            "assigned_mechanic__user",
        ).get(pk=repair_job.pk)

        return Response(
            RepairJobSerializer(repair_job, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class RepairJobDetailView(APIView):

    def get(self, request, repair_id):
        repair_job = get_object_or_404(
            repair_queryset_for_user(request.user),
            pk=repair_id,
        )

        if not can_view_job(request.user, repair_job):
            return Response(
                {"detail": "You cannot view this repair job."},
                status=status.HTTP_403_FORBIDDEN,
            )

        return Response(RepairJobSerializer(repair_job, context={"request": request}).data)


class RepairJobStatusView(APIView):

    ALLOWED_TRANSITIONS = {
        RepairJob.Status.VEHICLE_RECEIVED: {
            RepairJob.Status.INSPECTION,
            RepairJob.Status.AWAITING_CUSTOMER_APPROVAL,
            RepairJob.Status.IN_PROGRESS,
            RepairJob.Status.CANCELLED,
        },
        RepairJob.Status.INSPECTION: {
            RepairJob.Status.AWAITING_CUSTOMER_APPROVAL,
            RepairJob.Status.AWAITING_PARTS,
            RepairJob.Status.IN_PROGRESS,
            RepairJob.Status.CANCELLED,
        },
        RepairJob.Status.AWAITING_CUSTOMER_APPROVAL: {
            RepairJob.Status.IN_PROGRESS,
            RepairJob.Status.AWAITING_PARTS,
            RepairJob.Status.CANCELLED,
        },
        RepairJob.Status.AWAITING_PARTS: {
            RepairJob.Status.IN_PROGRESS,
            RepairJob.Status.CANCELLED,
        },
        RepairJob.Status.IN_PROGRESS: {
            RepairJob.Status.AWAITING_PARTS,
            RepairJob.Status.QUALITY_CHECK,
            RepairJob.Status.CANCELLED,
        },
        RepairJob.Status.QUALITY_CHECK: {
            RepairJob.Status.IN_PROGRESS,
            RepairJob.Status.COMPLETED,
        },
        RepairJob.Status.COMPLETED: set(),
        RepairJob.Status.CANCELLED: set(),
    }

    MECHANIC_TRANSITIONS = {
        RepairJob.Status.INSPECTION,
        RepairJob.Status.IN_PROGRESS,
        RepairJob.Status.QUALITY_CHECK,
        RepairJob.Status.COMPLETED,
    }

    def post(self, request, repair_id):
        with transaction.atomic():
            repair_job = get_object_or_404(
                RepairJob.objects.select_for_update(of=("self",)).select_related(
                    "branch",
                    "branch__workshop",
                    "customer",
                    "customer__user",
                    "vehicle",
                    "assigned_mechanic",
                    "assigned_mechanic__user",
                ),
                pk=repair_id,
            )

            manager_access = can_manage_branch(
                request.user,
                repair_job.branch,
            )
            mechanic_access = can_work_on_job(
                request.user,
                repair_job,
            )

            if not manager_access and not mechanic_access:
                return Response(
                    {"detail": "You cannot update this repair job."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            new_status = request.data.get("status")
            note = request.data.get("note", "")

            valid_statuses = [
                choice[0] for choice in RepairJob.Status.choices
            ]

            if new_status not in valid_statuses:
                return Response(
                    {"status": "Select a valid repair status."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if new_status not in self.ALLOWED_TRANSITIONS[repair_job.status]:
                return Response(
                    {"status": "This repair status transition is not allowed."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if (
                mechanic_access
                and not manager_access
                and new_status not in self.MECHANIC_TRANSITIONS
            ):
                return Response(
                    {"detail": "Mechanics cannot perform this status update."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            parsed_mileage = None
            if new_status == RepairJob.Status.COMPLETED:
                raw_mileage = request.data.get(
                    "service_mileage_km",
                    request.data.get(
                        "mileage",
                        request.data.get("current_mileage"),
                    ),
                )
                if raw_mileage not in (None, ""):
                    try:
                        parsed_mileage = int(raw_mileage)
                    except (TypeError, ValueError):
                        return Response(
                            {"mileage": "Provide a valid non-negative integer mileage."},
                            status=status.HTTP_400_BAD_REQUEST,
                        )
                    if parsed_mileage < 0:
                        return Response(
                            {"mileage": "Mileage cannot be negative."},
                            status=status.HTTP_400_BAD_REQUEST,
                        )

            record_repair_status(
                repair_job,
                new_status,
                request.user,
                note,
            )

            create_customer_notification(
                repair_job,
                "Repair status updated",
                f"Your vehicle repair status is now {repair_job.get_status_display()}.",
                send_email=(
                    new_status
                    in (
                        RepairJob.Status.COMPLETED,
                        RepairJob.Status.AWAITING_CUSTOMER_APPROVAL,
                    )
                ),
            )

            if new_status == RepairJob.Status.COMPLETED:
                appointment = repair_job.appointment
                if appointment and appointment.status not in (
                    Appointment.Status.COMPLETED,
                    Appointment.Status.CANCELLED,
                    Appointment.Status.REJECTED,
                ):
                    from appointments.models import AppointmentStatusHistory

                    prev_appt_status = appointment.status
                    appointment.status = Appointment.Status.COMPLETED
                    appointment.save(update_fields=["status", "updated_at"])
                    AppointmentStatusHistory.objects.create(
                        appointment=appointment,
                        previous_status=prev_appt_status,
                        new_status=Appointment.Status.COMPLETED,
                        changed_by=request.user,
                        note="Automatically completed when linked repair job completed.",
                    )

                if (
                    parsed_mileage is not None
                    and parsed_mileage > repair_job.vehicle.current_mileage
                ):
                    repair_job.vehicle.current_mileage = parsed_mileage
                    repair_job.vehicle.save(
                        update_fields=["current_mileage", "updated_at"]
                    )

                oil_changed = str(request.data.get("oil_changed", "")).strip().lower() in (
                    "true",
                    "1",
                    "yes",
                )
                if oil_changed:
                    from customers.models import VehicleServiceRecord
                    from customers.serializers import VehicleServiceRecordSerializer
                    from customers.views import (
                        _sync_vehicle_and_reminder_from_service_record,
                    )

                    rec_payload = {
                        "service_type": VehicleServiceRecord.ServiceType.OIL_CHANGE,
                        "service_date": request.data.get("service_date")
                        or timezone.localdate().isoformat(),
                        "service_mileage_km": (
                            parsed_mileage
                            if parsed_mileage is not None
                            else repair_job.vehicle.current_mileage
                        ),
                        "oil_type": request.data.get("oil_type", ""),
                        "notes": note or "Logged on repair completion.",
                        "auto_create_reminder": True,
                    }
                    if request.data.get("next_service_mileage_km") not in (None, ""):
                        rec_payload["next_service_mileage_km"] = request.data.get(
                            "next_service_mileage_km"
                        )
                    if request.data.get("next_service_date") not in (None, ""):
                        rec_payload["next_service_date"] = request.data.get(
                            "next_service_date"
                        )
                    rec_serializer = VehicleServiceRecordSerializer(data=rec_payload)
                    rec_serializer.is_valid(raise_exception=True)
                    auto_rem = rec_serializer.validated_data.pop(
                        "auto_create_reminder", True
                    )
                    svc_record = rec_serializer.save(
                        vehicle=repair_job.vehicle,
                        recorded_by=request.user,
                        branch=repair_job.branch,
                        repair_job=repair_job,
                    )
                    _sync_vehicle_and_reminder_from_service_record(
                        svc_record,
                        auto_create_reminder=auto_rem,
                        notify_customer=False,
                    )
                else:
                    evaluate_vehicle_reminders(repair_job.vehicle, notify=True)

        return Response(RepairJobSerializer(repair_job, context={"request": request}).data)


class RepairInspectionListCreateView(APIView):

    def get(self, request, repair_id):
        repair_job = get_object_or_404(
            repair_queryset_for_user(request.user),
            pk=repair_id,
        )

        if not can_view_job(request.user, repair_job):
            return Response(
                {"detail": "You cannot view these inspections."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = VehicleInspectionSerializer(
            repair_job.inspections.select_related("inspected_by"),
            many=True,
        )
        return Response(serializer.data)

    def post(self, request, repair_id):
        with transaction.atomic():
            repair_job = get_object_or_404(
                RepairJob.objects.select_for_update(of=("self",)).select_related(
                    "branch",
                    "branch__workshop",
                    "customer",
                    "customer__user",
                    "assigned_mechanic",
                ),
                pk=repair_id,
            )

            if not (
                can_manage_branch(request.user, repair_job.branch)
                or can_work_on_job(request.user, repair_job)
            ):
                return Response(
                    {"detail": "You cannot add an inspection to this repair."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            serializer = VehicleInspectionSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)

            inspection = serializer.save(
                repair_job=repair_job,
                inspected_by=request.user,
            )

            approval = RepairApproval.objects.create(
                repair_job=repair_job,
                inspection=inspection,
                amount=inspection.estimated_cost,
            )

            record_repair_status(
                repair_job,
                RepairJob.Status.AWAITING_CUSTOMER_APPROVAL,
                request.user,
                "Vehicle inspection completed. Awaiting customer approval.",
            )

            create_customer_notification(
                repair_job,
                "Inspection ready for approval",
                (
                    f"The workshop has completed an inspection. "
                    f"Estimated cost: {approval.amount}. "
                    "Please review and respond to the proposed work."
                ),
                Notification.NotificationType.CUSTOMER_APPROVAL,
            )

        return Response(
            {
                "inspection": VehicleInspectionSerializer(inspection).data,
                "approval": RepairApprovalSerializer(approval).data,
            },
            status=status.HTTP_201_CREATED,
        )


class RepairTaskListCreateView(APIView):

    def get(self, request, repair_id):
        repair_job = get_object_or_404(
            repair_queryset_for_user(request.user),
            pk=repair_id,
        )

        if not can_view_job(request.user, repair_job):
            return Response(
                {"detail": "You cannot view these repair tasks."},
                status=status.HTTP_403_FORBIDDEN,
            )

        tasks = repair_job.tasks.select_related(
            "assigned_mechanic",
            "assigned_mechanic__user",
        )

        return Response(
            RepairTaskSerializer(tasks, many=True).data
        )

    @transaction.atomic
    def post(self, request, repair_id):
        repair_job = get_object_or_404(
            RepairJob.objects.select_related("branch"),
            pk=repair_id,
        )

        if not can_manage_branch(request.user, repair_job.branch):
            return Response(
                {"detail": "Only workshop management can create repair tasks."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = RepairTaskSerializer(
            data=request.data,
            context={"repair_job": repair_job},
        )
        serializer.is_valid(raise_exception=True)

        task = serializer.save(repair_job=repair_job)

        if task.assigned_mechanic:
            create_notification(
                recipient=task.assigned_mechanic.user,
                notification_type=Notification.NotificationType.MECHANIC_ASSIGNMENT,
                title="Repair task assigned",
                message=f"You have been assigned: {task.title}.",
                related_url=f"/repairs/{repair_job.id}",
            )

        return Response(
            RepairTaskSerializer(task).data,
            status=status.HTTP_201_CREATED,
        )


class RepairTaskDetailView(APIView):

    @transaction.atomic
    def patch(self, request, repair_id, task_id):
        repair_job = get_object_or_404(
            RepairJob.objects.select_related("branch", "branch__workshop"),
            pk=repair_id,
        )
        task = get_object_or_404(
            RepairTask.objects.select_for_update(of=("self",)).select_related(
                "assigned_mechanic",
                "assigned_mechanic__user",
            ),
            pk=task_id,
            repair_job=repair_job,
        )

        manager_access = can_manage_branch(
            request.user,
            repair_job.branch,
        )

        mechanic_access = (
            task.assigned_mechanic_id is not None
            and task.assigned_mechanic.user_id == request.user.id
            and task.assigned_mechanic.is_active
        )

        if not manager_access and not mechanic_access:
            return Response(
                {"detail": "You cannot update this repair task."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if mechanic_access and not manager_access:
            if set(request.data.keys()) - {"status"}:
                return Response(
                    {"detail": "Mechanics may only update task status."},
                    status=status.HTTP_403_FORBIDDEN,
                )

        old_status = task.status
        old_mechanic_id = task.assigned_mechanic_id

        serializer = RepairTaskSerializer(
            task,
            data=request.data,
            partial=True,
            context={"repair_job": repair_job},
        )
        serializer.is_valid(raise_exception=True)

        updated_task = serializer.save()

        if (
            updated_task.status == RepairTask.Status.COMPLETED
            and old_status != RepairTask.Status.COMPLETED
        ):
            updated_task.completed_at = timezone.now()
            updated_task.save(update_fields=["completed_at"])

            owner = repair_job.branch.workshop.owner
            if request.user.id != owner.id:
                create_notification(
                    recipient=owner,
                    notification_type=Notification.NotificationType.REPAIR_UPDATE,
                    title="Repair task completed",
                    message=(
                        f"{request.user.username} completed task "
                        f"'{updated_task.title}' on repair job #{repair_job.id}."
                    ),
                    related_url=f"/repairs/{repair_job.id}",
                    send_push=True,
                    send_email=False,
                )
            if (
                repair_job.branch.manager_id
                and repair_job.branch.manager_id != owner.id
                and request.user.id != repair_job.branch.manager_id
                and repair_job.branch.manager.is_active
            ):
                create_notification(
                    recipient=repair_job.branch.manager,
                    notification_type=Notification.NotificationType.REPAIR_UPDATE,
                    title="Repair task completed",
                    message=(
                        f"{request.user.username} completed task "
                        f"'{updated_task.title}' on repair job #{repair_job.id}."
                    ),
                    related_url=f"/repairs/{repair_job.id}",
                    send_push=True,
                    send_email=False,
                )
        elif (
            updated_task.status != RepairTask.Status.COMPLETED
            and old_status == RepairTask.Status.COMPLETED
        ):
            updated_task.completed_at = None
            updated_task.save(update_fields=["completed_at"])

        if (
            updated_task.assigned_mechanic_id
            and updated_task.assigned_mechanic_id != old_mechanic_id
        ):
            create_notification(
                recipient=updated_task.assigned_mechanic.user,
                notification_type=Notification.NotificationType.MECHANIC_ASSIGNMENT,
                title="Repair task assigned",
                message=f"You have been assigned: {updated_task.title}.",
                related_url=f"/repairs/{repair_job.id}",
            )

        return Response(RepairTaskSerializer(updated_task).data)


class RepairApprovalRespondView(APIView):

    def post(self, request, repair_id, approval_id):
        decision = request.data.get("decision")
        customer_note = request.data.get("customer_note", "")

        if decision not in (
            RepairApproval.Decision.APPROVED,
            RepairApproval.Decision.DECLINED,
        ):
            return Response(
                {"decision": "Choose APPROVED or DECLINED."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            approval = get_object_or_404(
                RepairApproval.objects.select_for_update(of=("self",)).select_related(
                    "repair_job",
                    "repair_job__branch",
                    "repair_job__customer",
                    "repair_job__customer__user",
                    "repair_job__branch__workshop",
                ),
                pk=approval_id,
                repair_job_id=repair_id,
            )

            repair_job = approval.repair_job

            if repair_job.customer.user_id != request.user.id:
                return Response(
                    {"detail": "Only this repair's customer can respond."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            if approval.decision != RepairApproval.Decision.PENDING:
                return Response(
                    {"detail": "This approval has already been answered."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            approval.decision = decision
            approval.customer_note = customer_note
            approval.responded_at = timezone.now()
            approval.save(
                update_fields=[
                    "decision",
                    "customer_note",
                    "responded_at",
                ]
            )

            if decision == RepairApproval.Decision.APPROVED:
                if (
                    repair_job.status
                    == RepairJob.Status.AWAITING_CUSTOMER_APPROVAL
                ):
                    record_repair_status(
                        repair_job,
                        RepairJob.Status.IN_PROGRESS,
                        request.user,
                        "Customer approved the proposed repair work.",
                    )

                message = (
                    f"The customer approved the proposed work "
                    f"for repair job #{repair_job.id}."
                )
                title = "Repair work approved"
            else:
                # Declining an estimate does not cancel the repair job.
                # The workshop can discuss the estimate with the customer
                # and decide the next steps separately.

                message = (
                    f"The customer declined the proposed work "
                    f"for repair job #{repair_job.id}."
                )
                title = "Repair work declined"

            notify_workshop_owner(
                repair_job,
                title,
                message,
                Notification.NotificationType.CUSTOMER_APPROVAL,
            )

        return Response(RepairApprovalSerializer(approval).data)
