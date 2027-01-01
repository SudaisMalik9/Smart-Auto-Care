
from django.db import transaction
from django.db.models import Prefetch, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsCustomer
from notifications.models import Notification
from notifications.services import create_notification
from staff.models import BranchStaff
from workshops.access import managed_branches_for_user
from workshops.models import WorkshopBranch

from .models import (
    CustomerProfile,
    CustomerVehicle,
    MaintenanceReminder,
    VehicleServiceRecord,
)
from .serializers import (
    CustomerProfileSerializer,
    CustomerVehicleSerializer,
    MaintenanceReminderSerializer,
    MaintenanceReminderCompleteSerializer,
    VehicleServiceRecordSerializer,
)
from .services import (
    evaluate_customer_reminders,
    evaluate_reminder,
    evaluate_vehicle_reminders,
)


class CustomerProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = CustomerProfileSerializer
    permission_classes = [IsCustomer]
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        try:
            return CustomerProfile.objects.get(user=self.request.user)
        except CustomerProfile.DoesNotExist:
            raise NotFound("Customer profile was not found.")


class CustomerVehicleListCreateView(generics.ListCreateAPIView):
    serializer_class = CustomerVehicleSerializer
    permission_classes = [IsCustomer]

    def get_queryset(self):
        return (
            CustomerVehicle.objects.filter(
                customer__user=self.request.user,
                is_active=True,
            )
            .prefetch_related(
                Prefetch(
                    "service_records",
                    queryset=VehicleServiceRecord.objects.filter(
                        service_type=VehicleServiceRecord.ServiceType.OIL_CHANGE
                    ).order_by("-service_date", "-created_at"),
                    to_attr="_prefetched_oil_changes",
                )
            )
            .order_by("-created_at")
        )

    def perform_create(self, serializer):
        profile, created = CustomerProfile.objects.get_or_create(
            user=self.request.user
        )
        vehicle = serializer.save(customer=profile)
        vehicle_label = f"{vehicle.year} {vehicle.make} {vehicle.model}".strip()
        reg_suffix = (
            f" ({vehicle.registration_number})"
            if vehicle.registration_number
            else ""
        )
        create_notification(
            recipient=self.request.user,
            notification_type=Notification.NotificationType.SYSTEM,
            title="New vehicle registered",
            message=(
                f"Your vehicle {vehicle_label}{reg_suffix} has been added "
                f"to your Smart Auto Care garage."
            ),
            related_url=f"/customers/vehicles/{vehicle.id}/",
            send_push=True,
            send_email=True,
        )


class CustomerVehicleDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = CustomerVehicleSerializer
    permission_classes = [IsCustomer]
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        return CustomerVehicle.objects.filter(
            customer__user=self.request.user,
            is_active=True,
        )

    @transaction.atomic
    def perform_update(self, serializer):
        vehicle = serializer.save()
        evaluate_vehicle_reminders(vehicle, notify=True)


class CustomerVehicleDeleteView(generics.GenericAPIView):
    permission_classes = [IsCustomer]
    http_method_names = ["delete", "options"]

    def get_queryset(self):
        return CustomerVehicle.objects.filter(
            customer__user=self.request.user,
            is_active=True,
        )

    def delete(self, request, *args, **kwargs):
        vehicle = get_object_or_404(
            self.get_queryset(),
            pk=kwargs["pk"],
        )
        vehicle.is_active = False
        vehicle.save(update_fields=["is_active", "updated_at"])

        return Response(
            {"message": "Vehicle deactivated successfully."},
            status=200,
        )


class MaintenanceReminderListCreateView(generics.ListCreateAPIView):
    serializer_class = MaintenanceReminderSerializer
    permission_classes = [IsCustomer]

    def get_queryset(self):
        queryset = (
            MaintenanceReminder.objects.select_related(
                "vehicle", "vehicle__customer", "vehicle__customer__user"
            )
            .filter(
                vehicle__customer__user=self.request.user,
                vehicle__is_active=True,
            )
            .order_by("-created_at")
        )

        vehicle_id = (self.request.query_params.get("vehicle") or "").strip()
        status_filter = (
            self.request.query_params.get("status") or ""
        ).strip().upper()

        if vehicle_id:
            if not vehicle_id.isdigit():
                raise ValidationError({"vehicle": "Provide a valid vehicle ID."})
            queryset = queryset.filter(vehicle_id=int(vehicle_id))

        if status_filter:
            if status_filter not in MaintenanceReminder.Status.values:
                raise ValidationError({"status": "Invalid reminder status."})
            queryset = queryset.filter(status=status_filter)

        return queryset

    @transaction.atomic
    def perform_create(self, serializer):
        reminder = serializer.save()
        evaluate_reminder(
            reminder,
            current_mileage=reminder.vehicle.current_mileage,
            notify=True,
        )


class MaintenanceReminderDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = MaintenanceReminderSerializer
    permission_classes = [IsCustomer]
    http_method_names = ["get", "patch", "delete", "head", "options"]

    def get_queryset(self):
        return MaintenanceReminder.objects.select_related(
            "vehicle", "vehicle__customer", "vehicle__customer__user"
        ).filter(
            vehicle__customer__user=self.request.user,
            vehicle__is_active=True,
        )

    @transaction.atomic
    def perform_update(self, serializer):
        reminder = serializer.save()
        evaluate_reminder(
            reminder,
            current_mileage=reminder.vehicle.current_mileage,
            notify=True,
        )


class MaintenanceReminderCompleteView(APIView):
    permission_classes = [IsCustomer]

    @transaction.atomic
    def post(self, request, pk):
        reminder = get_object_or_404(
            MaintenanceReminder.objects.select_for_update(
                of=("self",)
            ).select_related(
                "vehicle", "vehicle__customer", "vehicle__customer__user"
            ),
            pk=pk,
            vehicle__customer__user=request.user,
            vehicle__is_active=True,
        )

        if reminder.status == MaintenanceReminder.Status.COMPLETED:
            raise ValidationError("This maintenance reminder is already completed.")

        serializer = MaintenanceReminderCompleteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        vehicle = reminder.vehicle
        completed_mileage = serializer.validated_data.get(
            "completed_mileage",
            vehicle.current_mileage,
        )

        if completed_mileage > vehicle.current_mileage:
            vehicle.current_mileage = completed_mileage
            vehicle.save(update_fields=["current_mileage", "updated_at"])

        reminder.status = MaintenanceReminder.Status.COMPLETED
        reminder.completed_at = timezone.now()
        reminder.completed_mileage = completed_mileage
        reminder.save(
            update_fields=[
                "status",
                "completed_at",
                "completed_mileage",
                "updated_at",
            ]
        )

        next_reminder = None
        if (
            serializer.validated_data.get("auto_schedule_next", False)
            and reminder.interval_km
        ):
            next_reminder = MaintenanceReminder.objects.create(
                vehicle=vehicle,
                title=reminder.title,
                description=reminder.description,
                interval_km=reminder.interval_km,
                last_service_mileage=completed_mileage,
                due_mileage=completed_mileage + reminder.interval_km,
                warning_threshold_km=reminder.warning_threshold_km,
                status=MaintenanceReminder.Status.ACTIVE,
            )

        evaluate_vehicle_reminders(vehicle, notify=True)

        return Response(
            {
                "message": "Maintenance reminder marked as completed.",
                "reminder": MaintenanceReminderSerializer(reminder).data,
                "next_reminder": (
                    MaintenanceReminderSerializer(next_reminder).data
                    if next_reminder is not None
                    else None
                ),
            },
            status=status.HTTP_200_OK,
        )


class MaintenanceReminderCheckView(APIView):
    permission_classes = [IsCustomer]

    @transaction.atomic
    def post(self, request):
        profile, _ = CustomerProfile.objects.get_or_create(user=request.user)
        vehicle_id = (
            request.data.get("vehicle")
            or request.query_params.get("vehicle")
            or ""
        )
        vehicle = None
        if str(vehicle_id).strip():
            if not str(vehicle_id).strip().isdigit():
                raise ValidationError({"vehicle": "Provide a valid vehicle ID."})
            vehicle = get_object_or_404(
                CustomerVehicle,
                pk=int(str(vehicle_id).strip()),
                customer=profile,
                is_active=True,
            )

        results = evaluate_customer_reminders(
            profile,
            vehicle=vehicle,
            notify=True,
        )

        due_reminders = [
            rem
            for rem, _, _ in results
            if rem.status
            in (
                MaintenanceReminder.Status.DUE,
                MaintenanceReminder.Status.OVERDUE,
            )
        ]
        notified_count = sum(1 for _, _, notified in results if notified)

        return Response(
            {
                "checked_count": len(results),
                "due_or_overdue_count": len(due_reminders),
                "notified_count": notified_count,
                "reminders": MaintenanceReminderSerializer(
                    due_reminders, many=True
                ).data,
            },
            status=status.HTTP_200_OK,
        )


def _authorized_branch_ids_for_staff(user):
    if user.role in (User.Role.WORKSHOP_OWNER, User.Role.BRANCH_MANAGER):
        return set(
            managed_branches_for_user(user).values_list("id", flat=True)
        )
    if user.role == User.Role.MECHANIC:
        return set(
            BranchStaff.objects.filter(
                user=user,
                is_active=True,
                branch__is_active=True,
                branch__workshop__is_active=True,
            ).values_list("branch_id", flat=True)
        )
    return set(
        BranchStaff.objects.filter(
            user=user,
            is_active=True,
            branch__is_active=True,
            branch__workshop__is_active=True,
        ).values_list("branch_id", flat=True)
    )


def _resolve_authorized_vehicle_and_branch(user, vehicle):
    """
    Verify that `user` is authorized to view/log service records for `vehicle`.
    Returns `(authorized: bool, default_branch: WorkshopBranch | None)`.
    - ADMIN: authorized.
    - CUSTOMER: authorized ONLY for their own active vehicle.
    - WORKSHOP_OWNER / BRANCH_MANAGER / MECHANIC / BranchStaff: authorized ONLY
      when the vehicle has an Appointment or RepairJob at a branch the user
      actively manages or works at. Arbitrary staff cannot access unrelated vehicles.
    """
    if user.role == User.Role.ADMIN:
        return True, None

    if user.role == User.Role.CUSTOMER:
        return vehicle.customer.user_id == user.id, None

    branch_ids = _authorized_branch_ids_for_staff(user)
    if not branch_ids:
        return False, None

    from appointments.models import Appointment
    from repairs.models import RepairJob

    latest_job = (
        RepairJob.objects.filter(vehicle=vehicle, branch_id__in=branch_ids)
        .select_related("branch")
        .order_by("-created_at")
        .first()
    )
    if latest_job is not None:
        return True, latest_job.branch

    latest_appt = (
        Appointment.objects.filter(vehicle=vehicle, branch_id__in=branch_ids)
        .select_related("branch")
        .order_by("-created_at")
        .first()
    )
    if latest_appt is not None:
        return True, latest_appt.branch

    return False, None


def _sync_vehicle_and_reminder_from_service_record(
    record, *, auto_create_reminder=True, notify_customer=False
):
    vehicle = record.vehicle
    if record.service_mileage_km > vehicle.current_mileage:
        vehicle.current_mileage = record.service_mileage_km
        vehicle.save(update_fields=["current_mileage", "updated_at"])

    if auto_create_reminder and (
        record.next_service_mileage_km is not None
        or record.next_service_date is not None
    ):
        interval_km = (
            record.next_service_mileage_km - record.service_mileage_km
            if record.next_service_mileage_km is not None
            and record.next_service_mileage_km > record.service_mileage_km
            else None
        )
        title = (
            "Next Oil Change"
            if record.service_type == VehicleServiceRecord.ServiceType.OIL_CHANGE
            else f"Next {record.get_service_type_display()}"
        )
        description_parts = []
        if record.oil_type:
            description_parts.append(f"Oil type: {record.oil_type}")
        if record.notes:
            description_parts.append(record.notes)

        reminder = MaintenanceReminder.objects.create(
            vehicle=vehicle,
            title=title,
            description=" | ".join(description_parts),
            interval_km=interval_km,
            last_service_mileage=record.service_mileage_km,
            due_mileage=record.next_service_mileage_km,
            due_date=record.next_service_date,
            status=MaintenanceReminder.Status.ACTIVE,
        )
        evaluate_reminder(reminder, notify=True)

    evaluate_vehicle_reminders(vehicle, notify=True)

    if notify_customer and record.recorded_by_id != vehicle.customer.user_id:
        next_parts = []
        if record.next_service_mileage_km is not None:
            next_parts.append(f"next due at {record.next_service_mileage_km} km")
        if record.next_service_date is not None:
            next_parts.append(f"on {record.next_service_date.isoformat()}")
        next_suffix = f" ({' / '.join(next_parts)})" if next_parts else ""
        create_notification(
            recipient=vehicle.customer.user,
            notification_type=Notification.NotificationType.MAINTENANCE_REMINDER,
            title=f"{record.get_service_type_display()} recorded",
            message=(
                f"{record.get_service_type_display()} logged for {vehicle} "
                f"at {record.service_mileage_km} km{next_suffix}."
            ),
            related_url=f"/customers/vehicles/{vehicle.id}/service-records/",
            send_push=True,
            send_email=False,
        )


class VehicleServiceRecordListCreateView(APIView):
    """
    GET  /api/customers/vehicles/<vehicle_id>/service-records/
    POST /api/customers/vehicles/<vehicle_id>/service-records/

    Allows the vehicle owner (Customer) OR authorized Workshop Staff / Mechanic
    who has serviced the vehicle to view and log manual service & oil-change records.
    """

    permission_classes = [IsAuthenticated]

    def _get_vehicle_or_403(self, request, vehicle_id):
        vehicle = get_object_or_404(
            CustomerVehicle.objects.select_related("customer", "customer__user"),
            pk=vehicle_id,
            is_active=True,
        )
        allowed, default_branch = _resolve_authorized_vehicle_and_branch(
            request.user, vehicle
        )
        if not allowed:
            raise PermissionDenied(
                "You do not have permission to access service records for this vehicle."
            )
        return vehicle, default_branch

    def get(self, request, vehicle_id):
        vehicle, _ = self._get_vehicle_or_403(request, vehicle_id)
        records = VehicleServiceRecord.objects.filter(vehicle=vehicle).select_related(
            "vehicle", "recorded_by", "branch", "repair_job"
        )
        service_type = (request.query_params.get("service_type") or "").strip().upper()
        if service_type:
            if service_type not in VehicleServiceRecord.ServiceType.values:
                raise ValidationError({"service_type": "Invalid service type."})
            records = records.filter(service_type=service_type)
        return Response(
            VehicleServiceRecordSerializer(records, many=True).data,
            status=status.HTTP_200_OK,
        )

    @transaction.atomic
    def post(self, request, vehicle_id):
        vehicle, default_branch = self._get_vehicle_or_403(request, vehicle_id)
        serializer = VehicleServiceRecordSerializer(
            data=request.data,
            context={"request": request, "vehicle": vehicle},
        )
        serializer.is_valid(raise_exception=True)

        auto_create_reminder = serializer.validated_data.pop(
            "auto_create_reminder", True
        )
        branch = serializer.validated_data.get("branch") or default_branch
        repair_job = serializer.validated_data.get("repair_job")

        if repair_job is not None:
            if repair_job.vehicle_id != vehicle.id:
                raise ValidationError(
                    {"repair_job": "This repair job does not belong to this vehicle."}
                )
            if branch is None:
                branch = repair_job.branch

        if request.user.role not in (User.Role.CUSTOMER, User.Role.ADMIN) and branch is not None:
            allowed_branches = _authorized_branch_ids_for_staff(request.user)
            if branch.id not in allowed_branches:
                raise PermissionDenied(
                    "You are not authorized to record service for this branch."
                )

        record = serializer.save(
            vehicle=vehicle,
            recorded_by=request.user,
            branch=branch,
        )
        _sync_vehicle_and_reminder_from_service_record(
            record,
            auto_create_reminder=auto_create_reminder,
            notify_customer=(request.user.role != User.Role.CUSTOMER),
        )
        return Response(
            VehicleServiceRecordSerializer(record).data,
            status=status.HTTP_201_CREATED,
        )


class VehicleServiceRecordDetailView(APIView):
    """
    GET / PATCH / DELETE /api/customers/service-records/<pk>/
    """

    permission_classes = [IsAuthenticated]

    def _get_record_or_403(self, request, pk, write=False):
        record = get_object_or_404(
            VehicleServiceRecord.objects.select_related(
                "vehicle",
                "vehicle__customer",
                "vehicle__customer__user",
                "recorded_by",
                "branch",
                "branch__workshop",
                "repair_job",
            ),
            pk=pk,
        )
        allowed, _ = _resolve_authorized_vehicle_and_branch(
            request.user, record.vehicle
        )
        if not allowed:
            raise PermissionDenied(
                "You do not have permission to access this service record."
            )
        if write and request.user.role not in (User.Role.CUSTOMER, User.Role.ADMIN):
            # Staff may only edit/delete records they created or belonging to their managed branch
            is_creator = record.recorded_by_id == request.user.id
            is_branch_mgr_or_owner = (
                record.branch_id is not None
                and record.branch_id in _authorized_branch_ids_for_staff(request.user)
                and request.user.role
                in (User.Role.WORKSHOP_OWNER, User.Role.BRANCH_MANAGER)
            )
            if not (is_creator or is_branch_mgr_or_owner):
                raise PermissionDenied(
                    "You may only modify service records created by you or your branch."
                )
        return record

    def get(self, request, pk):
        record = self._get_record_or_403(request, pk, write=False)
        return Response(VehicleServiceRecordSerializer(record).data)

    @transaction.atomic
    def patch(self, request, pk):
        record = self._get_record_or_403(request, pk, write=True)
        serializer = VehicleServiceRecordSerializer(
            record,
            data=request.data,
            partial=True,
            context={"request": request, "vehicle": record.vehicle},
        )
        serializer.is_valid(raise_exception=True)
        serializer.validated_data.pop("auto_create_reminder", None)
        updated = serializer.save()
        if updated.service_mileage_km > updated.vehicle.current_mileage:
            updated.vehicle.current_mileage = updated.service_mileage_km
            updated.vehicle.save(update_fields=["current_mileage", "updated_at"])
        evaluate_vehicle_reminders(updated.vehicle, notify=True)
        return Response(VehicleServiceRecordSerializer(updated).data)

    @transaction.atomic
    def delete(self, request, pk):
        record = self._get_record_or_403(request, pk, write=True)
        record.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
