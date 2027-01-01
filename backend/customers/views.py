
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsCustomer
from notifications.models import Notification
from notifications.services import create_notification

from .models import CustomerProfile, CustomerVehicle, MaintenanceReminder
from .serializers import (
    CustomerProfileSerializer,
    CustomerVehicleSerializer,
    MaintenanceReminderSerializer,
    MaintenanceReminderCompleteSerializer,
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
        return CustomerVehicle.objects.filter(
            customer__user=self.request.user,
            is_active=True,
        ).order_by("-created_at")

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
